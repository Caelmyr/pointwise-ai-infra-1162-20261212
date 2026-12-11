from hashlib import sha256
import json

from selvagemill.order.service import checked, compare, export, open_file, prepare, record
from selvagemill.window.contracts import Span
from support import STOCK, ShopCase


class TestOrder(ShopCase):
    def test_bytes_match_independent_file_checksum(self):
        offer = self.issue()
        path = self.home/'front.cut'
        export(offer,path)
        original = path.read_bytes()
        marker, digest, payload, trailing = original.split(b'\n')
        self.assertEqual((marker,trailing),(b'SELVAGE-CUT/1',b''))
        self.assertEqual(digest,sha256(payload).hexdigest().encode('ascii'))
        self.assertEqual(open_file(path),{**offer['order'],'sha256':sha256(original).hexdigest()})
        self.assertEqual(record(original),offer)

    def test_truncated_or_mutated_file_does_not_open(self):
        offer = self.issue()
        content = checked(offer)
        for raw, reason in ((content[:-1],'integrity'),(content[:-19],'integrity'),
                            (content+b'\n','integrity'),(b'something','unrecognized')):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError,reason):
                record(raw)
        with self.assertRaisesRegex(ValueError,'integrity'):
            record(content.replace(b'"begin":0',b'"begin":2'))

    def test_correct_checksum_still_rejects_reversed_stroke(self):
        order = self.issue()['order']
        order.update(begin=5,end=4)
        raw = json.dumps(order,sort_keys=True,separators=(',',':')).encode('ascii')
        wire = b'SELVAGE-CUT/1\n'+sha256(raw).hexdigest().encode('ascii')+b'\n'+raw+b'\n'
        with self.assertRaisesRegex(ValueError,'instruction record'):
            record(wire)
        order.update(begin=0,end=4)
        raw = json.dumps(order).encode('ascii')
        wire = b'SELVAGE-CUT/1\n'+sha256(raw).hexdigest().encode('ascii')+b'\n'+raw+b'\n'
        with self.assertRaisesRegex(ValueError,'not canonical'):
            record(wire)

    def test_bad_receipt_does_not_overwrite_existing_file(self):
        offer = self.issue()
        path = self.home/'front.cut'
        path.write_bytes(b'previous file')
        with self.assertRaisesRegex(ValueError,'receipt differ'):
            export({**offer,'sha256':'f'*64},path)
        self.assertEqual(path.read_bytes(),b'previous file')
        with self.assertRaisesRegex(ValueError,'invalid cut envelope'):
            checked({'data':None})

    def test_comparison_surfaces_range_overlap_and_predecessor(self):
        first = self.issue(); a = self.home/'first.cut'; b = self.home/'other.cut'
        second = prepare('other',STOCK,'e'*64,Span(2,6),first['sha256'])
        export(first,a); export(second,b)
        report = compare(a,b)
        self.assertEqual((report['original_length'],report['other_length'],report['overlap']),(3,4,1))
        self.assertTrue(report['handoff'])
        self.assertFalse(report['same_source'])
        self.assertTrue(compare(a,a)['same_bytes'])

    def test_archive_list_returns_the_original_survey_receipt(self):
        first = self.issue()
        self.call('scan',worker='scanner',revision=2,rows=[])
        other = self.issue(0,14,'other')
        rows = self.call('orders')['orders']
        self.assertEqual([row['ticket'] for row in rows],['front','other'])
        self.assertEqual([row['span'] for row in rows],[[0,3],[0,14]])
        self.assertEqual(rows[0]['sha256'],first['sha256'])
        self.assertNotEqual(rows[0]['source'],other['order']['source'])

    def test_provenance_follows_checksum_using_actual_portable_files(self):
        from selvagemill.order.service import ancestry, origin_index

        first = self.issue()
        second = prepare('next',STOCK,'e'*64,Span(2,3),first['sha256'])
        collection = {'next':second,'front':first}
        chain = ancestry(collection,'next')
        self.assertEqual([r['ticket'] for r in chain['chain']],['next','front'])
        self.assertIsNone(chain['missing'])
        self.assertEqual(ancestry({'next':second},'next')['missing'],first['sha256'])
        self.assertEqual(sum(r['continuations'] for r in origin_index(collection)),1)

    def test_order_check_reports_source_mismatch_without_rewriting_file(self):
        first = self.issue()
        self.assertTrue(self.call('order-check',ticket='front')['matches_survey'])
        self.call('scan',worker='scanner',revision=2,rows=[])
        repeated = self.call('order-check',ticket='front')
        self.assertTrue(repeated['valid_file'])
        self.assertTrue(repeated['matches_stock'])
        self.assertFalse(repeated['matches_survey'])
        self.assertEqual(repeated['sha256'],first['sha256'])
        self.assertEqual(repeated['extent'],[0,3])
