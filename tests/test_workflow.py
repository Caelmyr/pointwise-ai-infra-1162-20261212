"""End-to-end workflow verification through the real dispatch entry (apply).

Scenarios from the floor brief:
  A. 14 cells, threshold 4, zero-penalty defects at 4 and 8 delivered by two
     separate workers vs. one whole scan: identical margins, identical
     signable range, [0,7) rejected.
  B. An independent strip mounted on [10,14): cell 10 is cut, then the right
     worker revises to zero-penalty defects at 9 and 13. The continuation
     must resume at the shoe next cell, stop before the first protection cell,
     keep old receipts on the old edition, and leave the old ticket unable to
     command the unworked remainder.
"""
from selvagemill.mill.service import Store, apply
from selvagemill.profile.contracts import Margin
from support import STOCK, ShopCase


def scan(worker, revision, rows):
    return {'worker': worker, 'revision': revision, 'rows': rows}


class SplitStore:
    """Two independent shops: one whole scan, one two-process shard."""

    def __init__(self):
        self.whole = Store.rehearsal()
        self.shard = Store.rehearsal()
        for store in (self.whole, self.shard):
            anchor = store.connection()
            self._anchor = anchor
            apply(store, 'open', {'stock': STOCK.name, 'width': 14, 'threshold': 4})
        apply(self.whole, 'scan', {'stock': STOCK.name, **scan('whole', 1, [['snag', 4, 0], ['thin', 8, 0]])})
        apply(self.shard, 'scan', {'stock': STOCK.name, **scan('left', 1, [['snag', 4, 0]])})
        apply(self.shard, 'scan', {'stock': STOCK.name, **scan('right', 1, [['thin', 8, 0]])})


class TestShardParity(ShopCase):
    def setUp(self):
        super().setUp()
        self.parity = SplitStore()

    def profile(self, store):
        digest = apply(store, 'sources', {'stock': STOCK.name})['current']
        wire = apply(store, 'profile', {'stock': STOCK.name, 'source': digest})
        return Margin(wire['source'], wire['threshold'], tuple(wire['margin']), wire['scanned'])

    def test_split_and_batch_derive_identical_margins_and_windows(self):
        whole = self.profile(self.parity.whole)
        shard = self.profile(self.parity.shard)
        expected = [min((x - 4) ** 2, (x - 8) ** 2) for x in range(14)]
        self.assertEqual(list(whole.values), expected)
        self.assertEqual(list(shard.values), expected)
        self.assertEqual([i for i in range(14) if shard.allows(i)], [0, 1, 2, 6, 10, 11, 12, 13])
        for store in (self.parity.whole, self.parity.shard):
            windows = apply(store, 'windows', {'stock': STOCK.name})
            self.assertEqual([(w['begin'], w['end']) for w in windows['windows']],
                             [(0, 3), (6, 7), (10, 14)])
            plan = apply(store, 'cut-plan', {'stock': STOCK.name})
            self.assertEqual(plan['default'], {'begin': 10, 'end': 14, 'length': 4, 'datum': False})
            self.assertEqual(plan['rejoin']['window']['begin'], 0)

    def test_retransmitted_overlap_rows_count_once_and_keep_same_digest(self):
        # left re-sends its own record, and both workers report 'snag'
        apply(self.parity.shard, 'scan',
              {'stock': STOCK.name, **scan('left', 1, [['snag', 4, 0], ['snag', 4, 0]])})
        apply(self.parity.shard, 'scan',
              {'stock': STOCK.name, **scan('right', 2, [['thin', 8, 0], ['snag', 4, 0]])})
        shard = self.profile(self.parity.shard)
        whole = self.profile(self.parity.whole)
        self.assertEqual(list(shard.values), list(whole.values))
        self.assertEqual(len(apply(self.parity.shard, 'survey-span', {'stock': STOCK.name})['observations']), 2)

    def test_ticket_spanning_interior_protection_is_rejected_in_both_shops(self):
        for store in (self.parity.whole, self.parity.shard):
            with self.assertRaisesRegex(ValueError, 'protected cell'):
                apply(store, 'issue', {'stock': STOCK.name, 'ticket': 'bad', 'begin': 0, 'end': 7})

    def test_datum_head_ticket_and_feed_match_between_shops(self):
        results = []
        for store in (self.parity.whole, self.parity.shard):
            order = apply(store, 'issue', {'stock': STOCK.name, 'ticket': 'head', 'begin': 0, 'end': 3})
            key = {'bench': 'knife', 'ticket': 'head', 'sha256': order['sha256']}
            apply(store, 'seat', {'stock': STOCK.name, **key})
            run = apply(store, 'feed', {'stock': STOCK.name, **key, 'count': 3})
            results.append(([order['order']['begin'], order['order']['end']],
                            [r['position'] for r in run['receipts']],
                            run['clamp']['closed']))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0], ([0, 3], [0, 1, 2], True))

    def test_unscanned_strip_cannot_be_issued_but_explicit_empty_scan_is_clean(self):
        fresh = Store.rehearsal()
        anchor = fresh.connection()
        self.addCleanup(anchor.close)
        apply(fresh, 'open', {'stock': 'blank', 'width': 14, 'threshold': 4})
        with self.assertRaisesRegex(ValueError, 'no survey'):
            apply(fresh, 'issue', {'stock': 'blank', 'ticket': 'x'})
        apply(fresh, 'scan', {'stock': 'blank', **scan('eyes', 1, [])})
        order = apply(fresh, 'issue', {'stock': 'blank', 'ticket': 'x'})
        self.assertEqual([order['order']['begin'], order['order']['end']], [0, 14])


class TestContinuationAfterRevision(ShopCase):
    """Independent trial stock mounted [10,14), one cell cut, then revised."""

    def mount(self, store, stock, order, bench='knife'):
        key = {'bench': bench, 'ticket': order['order']['ticket'], 'sha256': order['sha256']}
        apply(store, 'seat', {'stock': stock, **key})
        return key

    def test_revision_continuation_stops_before_first_protection_cell(self):
        store = Store.rehearsal()
        anchor = store.connection()
        self.addCleanup(anchor.close)
        stock = 'trial'
        apply(store, 'open', {'stock': stock, 'width': 14, 'threshold': 4})
        apply(store, 'scan', {'stock': stock, **scan('eyes', 1, [['nick', 4, 0], ['thin', 8, 0]])})
        first = apply(store, 'issue', {'stock': stock, 'ticket': 'tail', 'begin': 10, 'end': 14})
        old_source = first['order']['source']
        key = self.mount(store, stock, first)
        run = apply(store, 'feed', {'stock': stock, **key})
        self.assertEqual([r['position'] for r in run['receipts']], [10])
        self.assertEqual(run['clamp']['next'], 11)
        self.assertFalse(run['clamp']['closed'])

        # legal revision: right worker now reports zero-penalty defects at 9 and 13
        apply(store, 'scan', {'stock': stock, **scan('eyes', 2, [['nick', 4, 0], ['thin', 9, 0], ['tear', 13, 0]])})
        new_digest = apply(store, 'sources', {'stock': stock})['current']
        self.assertNotEqual(new_digest, old_source)

        forecast = apply(store, 'next-stop', {'stock': stock})
        self.assertEqual((forecast['cursor'], forecast['stop'], forecast['workable'], forecast['protected']),
                         (11, 12, 1, 12))

        # continuation from the shoe next cell, current survey, stops at cell 12
        cont = apply(store, 'issue', {'stock': stock, 'ticket': 'tail-2', 'continuation': True})
        self.assertEqual([cont['order']['begin'], cont['order']['end']], [11, 12])
        self.assertEqual(cont['order']['source'], new_digest)
        self.assertEqual(cont['order']['previous'], first['sha256'])
        self.assertEqual(cont['order']['stock'], stock)

        # once the continuation exists, the old ticket cannot command any
        # unworked part; a direct feed into a protected cell is also refused
        with self.assertRaisesRegex(ValueError, 'superseded'):
            apply(store, 'feed', {'stock': stock, **key})

        # seating the continuation does not create a second clamp placement
        cont_key = {'bench': 'knife', 'ticket': 'tail-2', 'sha256': cont['sha256']}
        seated = apply(store, 'seat', {'stock': stock, **cont_key})['clamp']
        self.assertEqual((seated['next'], seated['terminal'], seated['closed']), (11, 14, False))
        second_run = apply(store, 'feed', {'stock': stock, **cont_key})
        self.assertEqual([r['position'] for r in second_run['receipts']], [11])
        self.assertEqual(second_run['receipts'][0]['source'], new_digest)
        # cell 12 is a protection cell and cannot be crossed
        self.assertTrue(second_run['clamp']['closed'])

        # handoff and receipt audits tie the pieces together
        report = apply(store, 'handoff', {'stock': stock, 'ticket': 'tail-2'})
        self.assertTrue(report['begins_at_shoe'])
        self.assertEqual((report['predecessor'], report['handoff_cursor'], report['already_cut']),
                         ('tail', 11, [11]))
        audit = apply(store, 'receipt-audit', {'stock': stock})
        self.assertEqual(audit['verified'], 2)
        self.assertEqual(audit['inconsistent'], [])
        segments = apply(store, 'segments', {'stock': stock})['segments']
        self.assertEqual([(s['ticket'], s['span'], s['continuous']) for s in segments],
                         [('tail', [10, 11], True), ('tail-2', [11, 12], True)])
        ancestry = apply(store, 'ancestry', {'stock': stock, 'ticket': 'tail-2'})
        self.assertEqual([row['ticket'] for row in ancestry['chain']], ['tail-2', 'tail'])

        # the old sheet and old edition remain retrievable offline
        retrieved = apply(store, 'retrieve', {'stock': stock, 'ticket': 'tail'})
        self.assertEqual(retrieved['sha256'], first['sha256'])
        old_profile = apply(store, 'profile', {'stock': stock, 'source': old_source})
        self.assertEqual(old_profile['source'], old_source)
        # cell 10 receipt keeps the edition it was actually cut under
        self.assertEqual(apply(store, 'position', {'stock': stock, 'position': 10})
                         ['record']['source'], old_source)

    def test_continuation_guard_rails(self):
        store = Store.rehearsal()
        anchor = store.connection()
        self.addCleanup(anchor.close)
        stock = 'trial2'
        apply(store, 'open', {'stock': stock, 'width': 14, 'threshold': 4})
        apply(store, 'scan', {'stock': stock, **scan('eyes', 1, [['nick', 4, 0], ['thin', 8, 0]])})
        first = apply(store, 'issue', {'stock': stock, 'ticket': 'tail', 'begin': 10, 'end': 14})
        key = self.mount(store, stock, first)
        apply(store, 'feed', {'stock': stock, **key})
        # revision makes the shoe cell itself protected
        apply(store, 'scan', {'stock': stock, **scan('eyes', 2, [['bad', 11, 0]])})
        with self.assertRaisesRegex(ValueError, 'protected'):
            apply(store, 'issue', {'stock': stock, 'ticket': 'stuck', 'continuation': True})
        # a fresh (non-continuation) ticket cannot be issued while mounted and
        # so cannot buy a second clamp placement
        with self.assertRaisesRegex(ValueError, 'already mounted'):
            apply(store, 'issue', {'stock': stock, 'ticket': 'rogue', 'begin': 0, 'end': 1})
        # continuation cannot begin anywhere but the shoe next cell
        apply(store, 'scan', {'stock': stock, **scan('eyes', 3, [['nick', 4, 0], ['thin', 8, 0]])})
        with self.assertRaisesRegex(ValueError, 'shoe next cell'):
            apply(store, 'issue', {'stock': stock, 'ticket': 'wrong', 'continuation': True,
                                   'begin': 12, 'end': 13})

    def test_unchained_sheet_and_protected_continuation_are_refused_at_the_clamp(self):
        store = Store.rehearsal()
        anchor = store.connection()
        self.addCleanup(anchor.close)
        stock = 'trial3'
        apply(store, 'open', {'stock': stock, 'width': 14, 'threshold': 4})
        apply(store, 'scan', {'stock': stock, **scan('eyes', 1, [['nick', 4, 0], ['thin', 8, 0]])})
        first = apply(store, 'issue', {'stock': stock, 'ticket': 'tail', 'begin': 10, 'end': 14})
        key = self.mount(store, stock, first)
        apply(store, 'feed', {'stock': stock, **key})
        # a sheet with no predecessor chain cannot take over the clamp
        from selvagemill.order.service import prepare
        from selvagemill.window.contracts import Span
        from selvagemill.survey.contracts import Stock
        rogue = prepare('rogue', Stock(stock, 14, 4), 'f' * 64, Span(11, 12))
        with self.assertRaisesRegex(ValueError, 'unknown ticket'):
            apply(store, 'seat', {'stock': stock, 'bench': 'knife',
                                  'ticket': 'rogue', 'sha256': rogue['sha256']})
        # a revision blocking every remaining cell leaves no continuation
        apply(store, 'scan', {'stock': stock, **scan('eyes', 2, [['block', 11, 0], ['block2', 12, 0],
                                                                  ['block3', 13, 0]])})
        with self.assertRaisesRegex(ValueError, 'cannot continue'):
            apply(store, 'issue', {'stock': stock, 'ticket': 'dead', 'continuation': True})
        # the clamp still owns the strip and the old receipts survive
        self.assertEqual(apply(store, 'clamp', {'stock': stock})['worked'], 1)
