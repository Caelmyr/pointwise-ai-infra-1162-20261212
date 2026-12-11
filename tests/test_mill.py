from concurrent.futures import ThreadPoolExecutor

from selvagemill.mill.service import Store, apply
from selvagemill.order.service import export
from support import ROWS, STOCK, ShopCase, batch


class TestMill(ShopCase):
    persistent = True

    def test_reopen_restores_cursor_and_receipt_at_same_version(self):
        original = self.issue(10,14); key = self.mount(original)
        self.call('feed',**key,count=2)
        version = self.store.series()
        self.store = Store(self.path)
        self.assertEqual(self.store.series(),version)
        self.assertEqual(self.call('clamp')['clamp']['next'],12)
        self.assertEqual(self.call('position',position=11)['record']['sha256'],original['sha256'])
        self.assertEqual([r['position'] for r in self.call('feed',**key,count=2)['receipts']],[12,13])

    def test_old_survey_and_portable_file_remain_retrievable_after_correction(self):
        original = self.issue(); name = original['order']['source']
        first = self.home/'original.cut'; copy = self.home/'restored.cut'
        export(original,first)
        self.call('scan',**batch(revision=2,rows=[['snag',6,0],ROWS[1]]))
        self.store = Store(self.path)
        self.assertNotEqual(self.call('sources')['current'],name)
        self.assertEqual(self.call('profile',source=name)['margin'][4],0)
        export(self.call('retrieve',ticket='front'),copy)
        self.assertEqual(copy.read_bytes(),first.read_bytes())

    def test_failed_scan_and_mount_emit_no_storage_version(self):
        before = self.store.series()
        with self.assertRaisesRegex(ValueError,'same scan revision'):
            self.call('scan',**batch(rows=[]))
        with self.assertRaisesRegex(ValueError,'unknown ticket'):
            self.call('seat',ticket='missing')
        self.assertEqual(before,self.store.series())
        self.assertIsNone(self.call('clamp')['clamp'])
        self.assertEqual(self.call('orders')['orders'],[])

    def test_data_pages_isolated_by_stock_name(self):
        stock = {'stock':'lye','width':10,'threshold':3}
        apply(self.store,'open',stock)
        apply(self.store,'scan',{'stock':'lye',**batch(rows=[])})
        order = apply(self.store,'issue',{'stock':'lye','ticket':'front'})
        self.assertEqual(order['order']['end'],10)
        self.assertEqual(self.call('orders')['orders'],[])
        self.assertEqual([row['stock'] for row in self.store.series()],['heather','lye'])
        with self.assertRaisesRegex(ValueError,'already exists'):
            apply(self.store,'open',stock)

    def test_concurrent_scan_writers_do_not_drop_rows(self):
        claims = [('east',[['t2',3,2]]),('west',[['t3',9,1]])]

        def enter(value):
            worker, rows = value
            return apply(Store(self.path),'scan',{'stock':STOCK.name,**batch(worker,rows=rows)})

        with ThreadPoolExecutor(max_workers=2) as pool:
            status = list(pool.map(enter,claims))
        self.assertEqual([row['status'] for row in status],['entered','entered'])
        view = self.call('sources')
        self.assertEqual([row['worker'] for row in view['workers']],['east','scanner','west'])
        self.assertEqual(len(self.call('survey-span')['observations']),4)

    def test_issue_retry_preserves_receipt_and_rejects_redefinition(self):
        first = self.issue()
        before = self.store.series()
        self.assertEqual(self.issue(),first)
        self.assertEqual(self.store.series(),before)
        with self.assertRaisesRegex(ValueError,'different cut window'):
            self.issue(10,14)
        self.mount(first)
        with self.assertRaisesRegex(ValueError,'already mounted'):
            self.issue(10,14,'other')
        self.assertEqual(len(self.call('orders')['orders']),1)

    def test_multiple_read_views_use_same_survey(self):
        name = self.issue()['order']['source']
        self.call('scan',**batch(revision=2,rows=[['snag',3,0],['thin',9,0]]))
        self.assertEqual(self.call('window-diff',before=name)['opened'],[5,7])
        self.assertEqual(self.call('window-diff',before=name)['blocked'],[2,10])
        current = self.call('survey-diff',before=name)
        self.assertEqual([r['id'] for r in current['changes']],['snag','thin'])
        self.assertEqual(self.call('profile-diff',before=name)['before'],name)

    def test_open_scope_keeps_empty_receipt_queries_independent(self):
        apply(self.store,'open',{'stock':'dry','width':9,'threshold':5})
        request = {'stock':'dry'}
        self.assertFalse(apply(self.store,'profile',request)['scanned'])
        with self.assertRaisesRegex(ValueError,'no clear window'):
            apply(self.store,'issue',{**request,'ticket':'p'})
        apply(self.store,'scan',{**request,**batch(rows=[])})
        order = apply(self.store,'issue',{**request,'ticket':'p'})
        self.assertEqual(order['order']['end'],9)
        self.assertIsNone(apply(self.store,'mounted',request)['mounted'])
        self.assertEqual(apply(self.store,'receipt-audit',request)['total'],0)
        self.assertEqual(self.call('orders')['orders'],[])

    def test_post_failure_does_not_authenticate_unseated_second_ticket(self):
        first = self.issue()
        other = self.issue(10,14,'tail')
        self.mount(first)
        version = self.store.series()
        with self.assertRaisesRegex(ValueError,'does not match'):
            self.call('feed',**self.order_key(other))
        self.assertEqual(self.store.series(),version)
        self.assertEqual(self.call('mounted')['mounted']['sha256'],first['sha256'])
        self.assertEqual(len(self.call('orders')['orders']),2)
        self.assertEqual(self.call('receipts')['length'],0)

    def test_transaction_rejects_overfeed_after_other_handle_closes_clamp(self):
        order = self.issue(10,14)
        key = self.mount(order)
        external = Store(self.path)
        apply(external,'feed',{'stock':STOCK.name,**key,'count':4})
        version = external.series()
        with self.assertRaisesRegex(ValueError,'mounted stroke'):
            self.call('feed',**key)
        self.assertEqual(self.store.series(),version)
        self.assertEqual(self.call('consumption')['cells'],[10,11,12,13])
        self.assertTrue(self.call('clamp')['clamp']['closed'])
