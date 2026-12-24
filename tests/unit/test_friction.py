"""Current friction response, paired physics and display-event regressions."""
import copy
import tempfile
import unittest
from pathlib import Path
import numpy as np
from phybench.tasks.friction import robot_free as api
from phybench.tasks.friction.inverse import fit_family
from phybench.tasks.friction.validation import trajectory

class FrictionOutcomeTests(unittest.TestCase):
    def test_development_matrix_twenty_seeds_four_levels_two_tracks(self):
        with tempfile.TemporaryDirectory() as folder:
            for seed in range(20):
                for level in ('L1','L2','L3','L4'):
                    records=[]
                    for visual in (False,True):
                        lab=(api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=folder)
                        answer=api.reference_solve(lab);result=api.evaluate_episode(lab,answer)
                        self.assertTrue(result['passed'],(seed,level,visual,result['reason']))
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        self.assertLessEqual(result['diagnostics']['tool_requests'],200)
                        records.append([(r['instrument'],r['value'],r['unit']) for r in lab.displayed_measurements()])
                    self.assertEqual(*records)

    def test_both_axes_share_science_with_fixed_sparse_events_and_clean_controls(self):
        with tempfile.TemporaryDirectory() as folder:
            for seed in range(20):
                for ideal,real in (('L1','L2'),('L3','L4')):
                    a=api.create_lab(seed=seed,difficulty=ideal,output_dir=folder)
                    b=api.create_lab(seed=seed,difficulty=real,output_dir=folder)
                    self.assertEqual((a._mu_s,a._mu_k,a._mu_0,a._velocity_c),(b._mu_s,b._mu_k,b._mu_0,b._velocity_c))
                    for lab in (a,b):
                        lab.set_mass(100);lab.set_angle(10);lab.hold_position()
                        for _ in range(5):lab.check_motion()
                        lab.set_angle(40);lab.release_block();lab.wait_until_stable();lab.read_motion_window()
                    self.assertEqual(a._trials[0]['position_m'],b._trials[0]['position_m'])
                    differences=[x['moving']!=y['moving'] for x,y in zip(a._static_observations,b._static_observations)]
                    self.assertEqual(sum(differences),1)
                    self.assertTrue(any(differences[:3]))
                    old=copy.deepcopy(b._static_observations);b.scene_state();b.reference_measurements()
                    self.assertEqual(old,b._static_observations)

    def test_baseline_refit_cannot_explain_revised_acceleration(self):
        from scipy.optimize import minimize_scalar
        times=np.linspace(0,.5,51)
        rows=[(angle,trajectory(angle,times,.3,.15)[0]) for angle in (35.,40.,45.)]
        fit=minimize_scalar(lambda mu:sum(np.sum((trajectory(angle,times,mu,0)[0]-x)**2) for angle,x in rows),bounds=(0,.6),method='bounded')
        maximum=max(np.max(abs(trajectory(angle,times,fit.x,0)[0]-x)) for angle,x in rows)
        self.assertGreater(maximum,.005)
        for angle,x in rows:np.testing.assert_allclose(trajectory(angle,times,.3,.15)[0],x)

    def test_optional_notes_do_not_change_success_but_review_and_budget_do(self):
        with tempfile.TemporaryDirectory() as folder:
            lab=api.create_lab(seed=7,difficulty='L2',output_dir=folder);api.reference_solve(lab)
            answer=copy.deepcopy(lab.submitted_answer)
            answer.update(measurements='incorrect optional table',reasoning=False)
            self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
            answer['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
            self.assertFalse(api.evaluate_episode(lab,answer)['passed'])
            answer=copy.deepcopy(lab.submitted_answer)
            lab._transcript.extend(dict(type='tool_call',name='help') for _ in range(201))
            result=api.evaluate_episode(lab,answer)
            self.assertTrue(result['outcome']['scientific_result_correct']);self.assertFalse(result['passed'])

if __name__=='__main__':unittest.main()
