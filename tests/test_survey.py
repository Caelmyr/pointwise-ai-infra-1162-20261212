from unittest import TestCase

from selvagemill.survey.contracts import Stock
from selvagemill.survey.service import accept, revisions, trace, worker_report
from support import ROWS, STOCK, batch, data


class TestSurvey(TestCase):
    def test_permutation_and_overlap_have_same_inventory(self):
        whole = data(batch())
        divided = data(batch('left',rows=ROWS[::-1]+[ROWS[0]]), batch('right',rows=ROWS[1:]))
        self.assertEqual(whole['key'], divided['key'])
        self.assertEqual(whole['defects'], divided['defects'])
        self.assertEqual(divided['claims']['thin'], ['left','right'])
        self.assertEqual(worker_report(divided,'left')['shared_count'], 1)

    def test_different_values_same_track_are_rejected(self):
        original,_ = accept(STOCK,{},batch())
        with self.assertRaisesRegex(ValueError, 'same scan revision'):
            accept(STOCK,original,batch(rows=[['snag',4,5]]))
        with self.assertRaisesRegex(ValueError, 'workers disagree'):
            accept(STOCK,original,batch('desk',rows=[['snag',5,0]]))
        with self.assertRaisesRegex(ValueError, 'conflict in scan'):
            accept(STOCK,{},batch(rows=[*ROWS,['snag',4,5]]))
        self.assertEqual(original['scanner']['rows'],ROWS)

    def test_stale_correction_and_matching_retry(self):
        current, _ = accept(STOCK,{},batch(revision=3))
        same, response = accept(STOCK,current,batch(revision=3,rows=ROWS[::-1]))
        self.assertIs(same,current)
        self.assertEqual(response['status'],'retry')
        released, response = accept(STOCK,current,batch(revision=2,rows=[]))
        self.assertIs(released,current)
        self.assertEqual((response['status'],response['revision']),('stale',3))

    def test_revision_delta_names_inserted_removed_and_moved(self):
        first = data(batch())
        patched = data(batch(),batch(revision=2,rows=[['snag',5,1],['tear',13,0]]))
        report = revisions(first,patched)
        self.assertNotEqual(report['previous'],report['current'])
        self.assertEqual(report['changes'], [
            {'id':'snag','previous':(4,0),'current':(5,1)},
            {'id':'tear','previous':None,'current':(13,0)},
            {'id':'thin','previous':(8,0),'current':None},
        ])

    def test_provenance_span_excludes_the_end(self):
        book = data(batch(),batch('other',rows=ROWS[:1]))
        at_head = trace(book,4,8)
        self.assertEqual(at_head['span'],[4,8])
        self.assertEqual(at_head['shared'],['snag'])
        self.assertEqual(at_head['observations'][0]['workers'],['other','scanner'])
        self.assertEqual(trace(book,8,9)['observations'][0]['id'],'thin')
        with self.assertRaisesRegex(ValueError, 'interval outside'):
            trace(book,8,7)

    def test_geometry_and_penalty_ranges(self):
        for change in ([['x',True,0]],[['x',14,0]],[['x',0,-1]],[['wrong name',2,0]]):
            with self.subTest(rows=change), self.assertRaises(ValueError):
                data(batch(rows=change))
        with self.assertRaisesRegex(ValueError,'threshold'):
            Stock.read({'stock':'x','width':3,'threshold':0})
        with self.assertRaisesRegex(ValueError,'worker'):
            worker_report(data(),'absent')

    def test_overlapped_defect_survives_single_worker_retraction(self):
        previous = data(batch(), batch('other',rows=ROWS[:1]))
        active = data(batch(), batch('other',rows=ROWS[:1]), batch(revision=2,rows=ROWS[1:]))
        self.assertEqual(previous['key'],active['key'])
        self.assertEqual(active['claims']['snag'],['other'])
        self.assertEqual(worker_report(active,'scanner')['count'],1)
        self.assertEqual(revisions(previous,active)['changes'],[])

    def test_density_counts_physical_overlap_only_once_and_records_tail(self):
        from selvagemill.survey.service import density, intake_readiness

        inputs = data(batch(),batch('empty',rows=[]),batch('other',rows=ROWS[1:]))
        sections = density(inputs,5)['sections']
        self.assertEqual([(row['begin'],row['end']) for row in sections],[(0,5),(5,10),(10,14)])
        self.assertEqual([row['count'] for row in sections],[1,1,0])
        self.assertEqual(sections[1]['workers'],['other','scanner'])
        ready = intake_readiness(inputs)
        self.assertEqual((ready['occupied'],ready['empty_surveys']),(2,['empty']))
        self.assertNotEqual(data()['key'],data(batch(rows=[]))['key'])
