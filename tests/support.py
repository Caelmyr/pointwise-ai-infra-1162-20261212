from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from selvagemill.mill.service import Store, apply
from selvagemill.profile.service import combined
from selvagemill.survey.contracts import Stock
from selvagemill.survey.service import accept, inventory

ROWS = [['snag', 4, 0], ['thin', 8, 0]]
STOCK = Stock('heather', 14, 4)


def batch(worker='scanner', revision=1, rows=ROWS):
    return {'worker':worker, 'revision':revision, 'rows':rows}


def data(*requests):
    scans = {}
    for request in requests:
        scans, _ = accept(STOCK, scans, request)
    return inventory(STOCK,scans)


def margin():
    return combined(data(batch()))


class ShopCase(TestCase):
    persistent = False

    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        self.path = self.home/'shop.sqlite'
        if self.persistent:
            self.store = Store(self.path)
        else:
            self.store = Store.rehearsal()
            anchor = self.store.connection()
            self.addCleanup(anchor.close)
        self.call('open', width=14, threshold=4)
        self.call('scan', **batch())

    def call(self, action, **kwargs):
        return apply(self.store,action,{'stock':STOCK.name,**kwargs})

    def issue(self, begin=0, end=3, ticket='front'):
        return self.call('issue', begin=begin, end=end, ticket=ticket)

    def order_key(self, order, bench='knife'):
        return {'bench':bench, 'ticket':order['order']['ticket'], 'sha256':order['sha256']}

    def mount(self, order):
        key = self.order_key(order)
        self.call('seat', **key)
        return key
