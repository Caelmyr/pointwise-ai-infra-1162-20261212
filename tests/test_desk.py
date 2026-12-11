from http.server import HTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
from urllib.request import Request, urlopen

from selvagemill.desk.http import dispatch, endpoint
from selvagemill.desk.service import bench, demo, replay
from selvagemill.order.service import export
from support import ShopCase


class TestDesk(ShopCase):
    def test_demo_exercises_real_order_and_all_piece_receipts(self):
        result = demo()
        report = result['run']
        self.assertEqual(result['file']['ticket'],'front')
        self.assertEqual(report['clamp']['terminal'],3)
        self.assertEqual(result['pieces']['worked'],3)
        self.assertEqual([row['position'] for row in report['receipts']],[0,1,2])
        self.assertTrue(all(r['sha256']==result['file']['sha256'] for r in report['receipts']))

    def test_measured_benchmark_reports_requested_geometry(self):
        result = bench(33)
        self.assertEqual((result['cells'],result['observations'],result['evaluated']),(33,17,33))
        self.assertGreater(result['cells_per_second'],0)
        self.assertGreater(result['p95_ms'],0)
        self.assertGreater(result['peak_bytes'],0)
        with self.assertRaisesRegex(ValueError,'outside 8'):
            bench(7)

    def test_seeded_split_replay_can_reproduce_the_same_difference(self):
        first = replay(6,307)
        self.assertEqual(first,replay(6,307))
        self.assertEqual(first['cases'],6)
        self.assertEqual(len(first['first_differences']),first['different'])
        self.assertTrue(all(x['one_worker']!=x['two_workers'] for x in first['first_differences']))
        with self.assertRaisesRegex(ValueError,'cases outside'):
            replay(0,307)

    def test_routes_and_failed_http_apply_leave_shop_unchanged(self):
        self.assertEqual(dispatch(self.store,'GET','/healthz').code,200)
        self.assertIn('/stock/receipts',dispatch(self.store,'GET','/routes').body['post'])
        before = dispatch(self.store,'GET','/shop').body
        self.assertEqual(dispatch(self.store,'GET','/stock/feed').code,405)
        self.assertEqual(dispatch(self.store,'POST','/stock/feed',[]).code,422)
        self.assertEqual(dispatch(self.store,'POST','/stock/feed',{'stock':'absent'}).code,404)
        self.assertEqual(dispatch(self.store,'GET','/shop').body,before)

    def test_real_http_socket_shares_the_shop_log(self):
        with HTTPServer(('127.0.0.1',0),endpoint(self.store)) as listener:
            listener.timeout = 2
            serving = Thread(target=listener.handle_request,daemon=True)
            serving.start()
            url = f'http://127.0.0.1:{listener.server_port}/stock/issue'
            payload = b'{"stock":"heather","ticket":"issued-from-http","begin":10,"end":14}'
            request = Request(url,data=payload,headers={'Content-Type':'application/json'})
            with urlopen(request,timeout=2) as response:
                self.assertEqual(response.headers['Cache-Control'],'no-store')
                receipt = json.load(response)
            serving.join(timeout=2)
        self.assertFalse(serving.is_alive())
        self.assertEqual(receipt,self.call('retrieve',ticket='issued-from-http'))

    def test_fresh_process_can_check_offline_file_without_shop_log(self):
        receipt = self.issue()
        path = self.home/'out.cut'; export(receipt,path)
        disconnected = self.home/'away'; disconnected.mkdir()
        src = Path(__file__).resolve().parents[1]/'src'
        process = subprocess.run([sys.executable,'-m','selvagemill','inspect',str(path)],
                                 cwd=disconnected,env={**os.environ,'PYTHONPATH':str(src)},
                                 capture_output=True,text=True,timeout=2,check=True)
        actual = json.loads(process.stdout)
        self.assertEqual(actual,{**receipt['order'],'sha256':receipt['sha256']})
        self.assertEqual(list(disconnected.iterdir()),[])

    def test_shop_mounts_reports_open_and_closed_fixtures(self):
        empty = dispatch(self.store,'GET','/mounts').body
        self.assertEqual(empty,{'stock_count':1,'mounts':[],'open_clamps':0})
        order = self.issue()
        key = self.mount(order)
        self.assertEqual(dispatch(self.store,'GET','/mounts').body['open_clamps'],1)
        self.call('feed',**key,count=3)
        completed = dispatch(self.store,'GET','/mounts').body
        self.assertEqual(completed['open_clamps'],0)
        self.assertEqual(completed['mounts'],[{'stock':'heather','bench':'knife','closed':True,'worked':3}])
