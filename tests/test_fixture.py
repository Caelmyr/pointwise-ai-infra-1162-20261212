from selvagemill.fixture.service import batches, remaining
from support import ShopCase


class TestFixture(ShopCase):
    def test_different_clamp_cannot_take_over_the_stock(self):
        first, second = self.issue(), self.issue(10,14,'stock')
        start = self.mount(first)
        self.assertEqual(self.call('seat',**start)['clamp']['next'],0)
        with self.assertRaisesRegex(ValueError,'sole clamp placement'):
            self.call('seat',**self.order_key(second,'different'))
        with self.assertRaisesRegex(ValueError,'sole clamp placement'):
            self.call('seat',**self.order_key(first,'different'))
        self.assertEqual(self.call('mounted')['mounted']['sha256'],first['sha256'])

    def test_receipts_move_same_cursor_and_return_a_true_head_piece(self):
        order = self.issue(); key = self.mount(order)
        first = self.call('feed',**key,count=2)
        self.assertEqual([row['position'] for row in first['receipts']],[0,1])
        self.assertEqual(self.call('clamp')['remaining'],1)
        self.assertTrue(self.call('clamp')['has_datum'])
        end = self.call('feed',**key)
        self.assertTrue(end['clamp']['closed'])
        self.assertEqual(end['clamp']['next'],3)
        self.assertEqual(self.call('segments')['segments'][0]['span'],[0,3])

    def test_feed_uses_original_ticket_digest_and_bench(self):
        order = self.issue(10,14); key = self.mount(order)
        for edits, reason in [({'bench':'elsewhere'},'different bench'),
                              ({'ticket':'another'},'does not match'),({'sha256':'f'*64},'does not match')]:
            with self.subTest(edits=edits), self.assertRaisesRegex(ValueError,reason):
                self.call('feed',**{**key,**edits})
        self.assertEqual(self.call('clamp')['clamp']['next'],10)
        self.assertEqual(self.call('receipts')['length'],0)
        self.assertEqual(self.call('feed',**key)['receipts'][0]['source'],order['order']['source'])

    def test_excessive_feed_rejects_entire_request(self):
        order = self.issue(); key = self.mount(order)
        self.call('feed',**key,count=2)
        with self.assertRaisesRegex(ValueError,'mounted stroke'):
            self.call('feed',**key,count=2)
        self.assertEqual(self.call('clamp')['clamp']['next'],2)
        self.assertIsNone(self.call('position',position=2)['record'])
        self.assertEqual(self.call('receipts')['length'],2)

    def test_lock_is_bench_bound_and_keeps_previously_cut_cells(self):
        order = self.issue(10,14); key = self.mount(order)
        self.call('feed',**key)
        with self.assertRaisesRegex(ValueError,'mounted bench'):
            self.call('lock',bench='other')
        self.assertEqual(self.call('remaining',start=10,end=13)['positions'],[11,12])
        locked = self.call('lock',bench='knife')
        self.assertTrue(locked['clamp']['closed'])
        self.assertEqual(locked['remaining'],0)
        self.assertEqual(self.call('receipts')['length'],1)
        with self.assertRaisesRegex(ValueError,'mounted stroke'):
            self.call('feed',**key)

    def test_receipt_query_respects_exclusive_end(self):
        order = self.issue(); key = self.mount(order)
        self.call('feed',**key,count=3)
        view = self.call('receipts',start=1,end=2)
        self.assertEqual([row['position'] for row in view['receipts']],[1])
        self.assertFalse(view['has_datum'])
        with self.assertRaisesRegex(ValueError,'outside stock'):
            self.call('receipts',start=2,end=1)
        self.assertEqual(batches({}),{'worked':0,'segments':[]})
        self.assertEqual(remaining(None,0,14,14)['positions'],[])

    def test_piece_query_and_consumption_report_actual_progress(self):
        order = self.issue(10,14)
        key = self.mount(order)
        self.call('feed',**key,count=2)
        piece = self.call('piece',begin=10,length=4)
        self.assertFalse(piece['complete'])
        self.assertEqual(piece['gaps'],[[12,14]])
        self.assertEqual(piece['sources'],[order['order']['source']])
        self.assertTrue(self.call('piece',begin=10,length=2)['complete'])
        self.assertEqual(self.call('consumption')['span'],[10,12])
        self.assertEqual(self.call('consumption')['next'],12)

    def test_receipt_audit_checks_file_and_extent_independently(self):
        from selvagemill.fixture.service import verify_receipts

        order = self.issue()
        done = self.call('feed',**self.mount(order),count=2)['receipts']
        entries = {'0':done[0],'1':{**done[1],'source':'f'*64},
                   '3':{**done[1],'position':3},'4':{**done[1],'position':4,'ticket':'absent'}}
        audit = verify_receipts(entries,{'front':order})
        self.assertEqual(audit['verified'],1)
        self.assertEqual([r['position'] for r in audit['inconsistent']],[1,3,4])
        self.assertEqual(self.call('receipt-audit')['verified'],2)

    def test_next_stop_reads_current_margin_and_existing_cursor(self):
        order = self.issue(10,14)
        key = self.mount(order)
        self.call('feed',**key)
        self.call('scan',worker='scanner',revision=2,rows=[['snag',4,0],['thin',9,0],['tear',13,0]])
        forecast = self.call('next-stop')
        self.assertEqual((forecast['cursor'],forecast['stop'],forecast['workable']),(11,12,1))
        self.assertNotEqual(forecast['source'],order['order']['source'])
        self.assertEqual(self.call('position',position=10)['record']['source'],order['order']['source'])
        self.assertEqual(self.call('clamp')['clamp']['ticket'],'front')
