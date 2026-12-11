from random import Random
from unittest import TestCase

from selvagemill.profile.contracts import Margin
from selvagemill.profile.service import combined, compare, coverage, explain, fragment, lower_line, table
from support import batch, data, margin


class TestProfile(TestCase):
    def test_exact_lower_envelope_against_direct_oracle(self):
        rng = Random(513)
        for width in (1,5,17,57):
            for count in (1,2,8,23):
                with self.subTest(width=width,count=count):
                    rows = [[str(i),rng.randrange(width),rng.randrange(10**3)] for i in range(count)]
                    target = [min((x-p)**2+w for _,p,w in rows) for x in range(width)]
                    self.assertEqual(lower_line(width,rows),target)
                    self.assertEqual(lower_line(width,rows[::-1]),target)

    def test_coincident_and_large_penalties_keep_exact_integer_ties(self):
        rows = [['bad',0,10**9],['first',0,0],['last',6,0],['middle',3,10**9]]
        result = lower_line(7,rows)
        self.assertEqual(result,[0,1,4,9,4,1,0])
        self.assertTrue(all(type(value) is int for value in result))
        self.assertEqual(lower_line(7,rows[:-1]),result)

    def test_no_scan_blocks_all_and_clean_explicit_scan_has_no_marks(self):
        pending = combined(data())
        explicit = combined(data(batch(rows=[])))
        self.assertEqual(pending.values,explicit.values)
        self.assertEqual(coverage(pending)['protected'],14)
        self.assertFalse(pending.allows(0))
        self.assertTrue(explicit.allows(0))
        self.assertEqual(coverage(explicit)['cuttable'],14)
        self.assertEqual(coverage(explicit)['bins'],[])

    def test_window_report_includes_near_and_exact_boundary(self):
        cut = fragment(margin(),1,5)
        self.assertEqual(cut['range'],[1,5])
        self.assertEqual([item['margin'] for item in cut['values']],[9,4,1,0])
        self.assertEqual([item['cuttable'] for item in cut['values']],[True,True,False,False])
        with self.assertRaisesRegex(ValueError,'outside stock'):
            fragment(margin(),0,15)

    def test_partial_block_uses_physical_tail_bounds(self):
        blocks = table(margin(),5)['blocks']
        self.assertEqual([(b['start'],b['end']) for b in blocks],[(0,5),(5,10),(10,14)])
        self.assertEqual(blocks[-1],{'start':10,'end':14,'minimum':4,'maximum':25,'clear':4})
        with self.assertRaisesRegex(ValueError,'stride'):
            table(margin(),False)

    def test_comparison_includes_clearance_change_without_cost_data(self):
        pending = combined(data())
        explicit = combined(data(batch(rows=[])))
        changes = compare(pending,explicit)['changes']
        self.assertEqual(len(changes),14)
        self.assertIsNone(changes[0]['after'])
        self.assertTrue(changes[-1]['cuttable'])
        with self.assertRaisesRegex(ValueError,'different stock widths'):
            compare(pending,Margin('short',4,(0,),True))

    def test_explanation_retains_signed_distances_and_witnesses(self):
        witness = explain(data(batch()),6)
        self.assertEqual(witness['position'],6)
        self.assertEqual([row['id'] for row in witness['observations']],['snag','thin'])
        self.assertEqual([row['distance'] for row in witness['observations']],[2,-2])
        self.assertEqual([row['cost'] for row in witness['observations']],[4,4])
        with self.assertRaisesRegex(ValueError,'outside stock'):
            explain(data(batch()),-1)

    def test_margin_bands_use_inclusive_upper_limits(self):
        from selvagemill.profile.service import bands

        report = bands(margin(),[0,1,4])
        self.assertEqual(report['counts'],[2,4,3,5])
        self.assertEqual(report['unmeasured'],0)
        self.assertEqual(bands(combined(data(batch(rows=[]))),[4])['unmeasured'],14)
        with self.assertRaisesRegex(ValueError,'ascending'):
            bands(margin(),[0,0])
        self.assertEqual(sum(bands(margin(),[])['counts']),14)

    def test_interval_worst_and_transitions_report_sensor_positions(self):
        from selvagemill.profile.service import transitions, worst

        report = worst(margin(),2,12)
        self.assertEqual(report['minimum_cells'],[4,8])
        self.assertEqual(report['minimum'],0)
        self.assertEqual(report['protected_count'],6)
        self.assertEqual(report['first_protected'],3)
        self.assertEqual([r['position'] for r in transitions(margin(),2,12)['edges']],[2,3,6,7,10])
        self.assertIsNone(worst(margin(),2,2)['first_protected'])

    def test_requested_profile_retains_sparse_coordinate_order(self):
        from selvagemill.profile.service import profile_at

        current = data(batch())
        marks = profile_at(current,[13,2,13,4])['marks']
        self.assertEqual([row['position'] for row in marks],[13,2,13,4])
        self.assertEqual([row['margin'] for row in marks],[25,4,25,0])
        self.assertFalse(marks[-1]['clear'])
        self.assertTrue(profile_at(data(),[0])['unscanned'])
        with self.assertRaisesRegex(ValueError,'outside stock'):
            profile_at(current,[14])
