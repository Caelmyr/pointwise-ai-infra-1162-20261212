from unittest import TestCase

from selvagemill.profile.service import combined
from selvagemill.window.service import (Span, cut_plan, datum_span, default_span, lost_stock, obstruction,
                                        partition, rail_capacity, recommendations, repeatable_prefix, verify)
from support import batch, data, margin


class TestWindow(TestCase):
    def test_terminal_clean_run_and_datum_are_separate(self):
        options = recommendations(margin())
        self.assertEqual([(r['begin'],r['end']) for r in options['windows']],[(0,3),(6,7),(10,14)])
        self.assertEqual(options['datum']['length'],3)
        self.assertEqual(options['longest']['length'],4)
        self.assertFalse(options['longest']['datum'])
        self.assertEqual(datum_span(margin()),Span(0,3))
        self.assertEqual(default_span(margin()),Span(10,14))

    def test_valid_window_round_trips_and_protected_end_is_rejected(self):
        result = verify(margin(),Span.read({'begin':10,'end':14},14))
        self.assertEqual(result,Span(10,14))
        with self.assertRaisesRegex(ValueError,'protected cell'):
            verify(margin(),Span(0,4))
        with self.assertRaisesRegex(ValueError,'protected cell'):
            verify(margin(),Span(0,7))
        with self.assertRaisesRegex(ValueError,'outside stock'):
            Span.read({'begin':5,'end':5},14)

    def test_obstruction_reports_interior_and_first_usable_prefix(self):
        detail = obstruction(margin(),Span(0,7))
        self.assertEqual(detail['blocked'],[3,4,5])
        self.assertEqual(detail['prefix'],Span(0,3).wire())
        self.assertIsNone(repeatable_prefix(margin(),Span(3,7)))
        self.assertEqual(repeatable_prefix(margin(),Span(10,14)),Span(10,14))

    def test_minimum_filter_changes_available_datum_only(self):
        options = recommendations(margin(),4)
        self.assertIsNone(options['datum'])
        self.assertEqual(options['longest']['begin'],10)
        self.assertEqual(len(options['windows']),1)
        self.assertEqual(recommendations(margin(),5)['windows'],[])
        with self.assertRaisesRegex(ValueError,'minimum'):
            recommendations(margin(),0)

    def test_capacity_accounts_for_multiple_placements_per_window(self):
        rows = rail_capacity(margin(),[1,3,4])['requests']
        self.assertEqual([(row['clean_windows'],row['opportunities']) for row in rows],[(3,8),(2,3),(1,1)])
        self.assertEqual([row['can_keep_datum'] for row in rows],[True,True,False])
        with self.assertRaisesRegex(ValueError,'requested length'):
            rail_capacity(margin(),[15])
        with self.assertRaisesRegex(ValueError,'up to 32'):
            rail_capacity(margin(),[1]*33)

    def test_partition_retains_non_aligned_tail(self):
        report = partition(margin(),Span(2,10),3)['sections']
        self.assertEqual([(r['window']['begin'],r['window']['end']) for r in report],[(2,5),(5,8),(8,10)])
        self.assertEqual([row['protected'] for row in report],[2,2,2])
        self.assertEqual([row['first_blocked'] for row in report],[3,5,8])
        with self.assertRaisesRegex(ValueError,'reading unit'):
            partition(margin(),Span(0,2),3)

    def test_regular_revision_can_open_and_close_positions(self):
        current = combined(data(batch(rows=[['snag',3,0],['thin',9,0]])))
        detail = lost_stock(margin(),current)
        self.assertEqual(detail['blocked'],[2,10])
        self.assertEqual(detail['opened'],[5,7])
        self.assertNotEqual(detail['before'],detail['after'])

    def test_head_clearance_stays_inside_clear_run(self):
        from selvagemill.window.service import head_clearance

        report = head_clearance(margin(),12)
        self.assertEqual((report['before'],report['after']),(2,1))
        self.assertEqual(report['window'],Span(10,14).wire())
        self.assertEqual(head_clearance(margin(),5)['window'],None)
        self.assertEqual(head_clearance(margin(),0)['before'],0)
        with self.assertRaisesRegex(ValueError,'outside stock'):
            head_clearance(margin(),14)

    def test_bounded_reposition_and_fit_do_not_offer_protected_slots(self):
        from selvagemill.window.service import parallel_options, placement

        options = parallel_options(margin(),Span(5,7),5)['options']
        self.assertEqual([r['offset'] for r in options],[-4,5])
        self.assertEqual([r['choices'] for r in options],[2,1])
        first = placement(margin(),2)
        self.assertEqual(first['first_fit'],Span(0,2).wire())
        self.assertEqual(first['least_waste'],Span(0,3).wire())
        self.assertEqual(first['waste'],1)
        self.assertEqual(placement(margin(),5)['least_waste'],None)

    def test_common_windows_require_both_margin_editions(self):
        from selvagemill.window.service import meeting

        revised = combined(data(batch(rows=[['snag',3,0],['thin',9,0]])))
        overlap = meeting(margin(),revised,2)
        self.assertEqual(overlap['common'],[Span(0,2).wire(),Span(11,14).wire()])
        self.assertNotEqual(overlap['current'],overlap['previous'])
        self.assertEqual(meeting(margin(),revised,4)['common'],[])
        with self.assertRaisesRegex(ValueError,'common window length'):
            meeting(margin(),revised,0)

    def test_cut_plan_separates_datum_rejoin_from_generic_stock(self):
        plan = cut_plan(margin())
        self.assertEqual(plan['rejoin']['window'],Span(0,3).wire())
        self.assertEqual(plan['generic']['window'],Span(10,14).wire())
        self.assertEqual(plan['default'],Span(10,14).wire())
        # the rejoin piece abandons the other two clean runs
        self.assertEqual(plan['rejoin']['abandoned_cuttable'],[6,10,11,12,13])
        self.assertEqual(plan['generic']['abandoned_cuttable'],[0,1,2,6])
        self.assertEqual(plan['protected_cells'],[3,4,5,7,8,9])
        self.assertIn('longest-cuttable-run', plan['policy'])
        pending = cut_plan(combined(data()))
        self.assertFalse(pending['scanned'])
        self.assertIsNone(pending['default'])
