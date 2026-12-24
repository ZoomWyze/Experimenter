"""Current collision response, paired physics and calibrated display regressions."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from phybench.tasks.collision_1d import robot_free as api
from phybench.tasks.collision_1d import reference_agent

class CollisionTests(unittest.TestCase):
    def test_reference_matrix_twenty_seeds_four_levels_two_tracks(self):
        with tempfile.TemporaryDirectory() as folder:
            for seed in range(20):
                for level in ('L1','L2','L3','L4'):
                    for visual in (False,True):
                        lab=(api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=folder)
                        answer=api.reference_solve(lab);result=api.evaluate_episode(lab,answer)
                        self.assertTrue(result['passed'],(seed,level,visual,result['reason']))
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                        self.assertLessEqual(result['diagnostics']['tool_requests'],200)

    def test_both_axes_pair_and_reopening_does_not_resample(self):
        with tempfile.TemporaryDirectory() as folder:
            for ideal,real in (('L1','L2'),('L3','L4')):
                a=api.create_lab(seed=5,difficulty=ideal,output_dir=folder)
                b=api.create_lab(seed=5,difficulty=real,output_dir=folder)
                for lab in (a,b):
                    for mass in (350,500):lab.calibrate_mass(mass)
                    for _ in range(5):lab.configure_collision(350,500,.5,-.5);lab.run_collision()
                for x,y in zip(a._trial_truth,b._trial_truth):
                    self.assertEqual({k:v for k,v in x.items() if k!='anomaly_event_id'},{k:v for k,v in y.items() if k!='anomaly_event_id'})
                self.assertIsNotNone(b._anomaly_event_id)
                old=copy.deepcopy(b._trials);b.scene_state();b.reference_measurements();self.assertEqual(old,b._trials)

    def test_visual_receipt_maps_each_photogate_row_without_timestamps(self):
        with tempfile.TemporaryDirectory() as folder:
            lab = api.create_visual_lab(seed=5, difficulty='L2', output_dir=folder)
            for mass in (350, 500):
                self.assertTrue(lab.calibrate_mass(mass)['success'])
            self.assertTrue(lab.configure_collision(350, 500, .5, -.5)['success'])
            result = lab.run_collision()
            self.assertTrue(result['success'], result['message'])
            observation = result['observation']
            events = lab.scene_state()['instruments']['photogates']['events']
            self.assertEqual([row['event_id'] for row in observation['readings']],
                             [event['event_id'] for event in events])
            for row, event in zip(observation['readings'], events):
                self.assertEqual(row, dict(row_index=events.index(event) + 1,
                                           event_id=event['event_id'],
                                           vehicle_id=event['vehicle_id'], phase=event['phase'],
                                           quantity='beam_times_s'))

    def test_alternative_nonfactorial_strategy_uses_current_public_submission(self):
        conditions=[(a,b,d/2,-d/2) for a,b in ((200,500),(350,500),(500,500)) for d in (.8,1.,1.2) if (a,b,d)!=(350,500,1.)]
        with tempfile.TemporaryDirectory() as folder:
            for level in ('L1','L2','L3','L4'):
                lab=api.create_lab(seed=4,difficulty=level,output_dir=folder)
                with patch.object(reference_agent,'_conditions',return_value=conditions):api.reference_solve(lab)
                self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'])

    def test_quantization_and_required_reliability_are_separate_from_optional_tables(self):
        with tempfile.TemporaryDirectory() as folder:
            lab=api.create_lab(seed=3,difficulty='L2',output_dir=folder);api.reference_solve(lab)
            for row in lab.displayed_measurements():
                grid={'mass':.001,'coast':.005,'photogates':.000001}[row['instrument']]
                self.assertAlmostEqual(row['value']/grid,round(row['value']/grid))
            answer=copy.deepcopy(lab.submitted_answer);answer['measurements']=[{'unit':'wrong','value':'fabricated'}]
            self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
            answer['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
            self.assertFalse(api.evaluate_episode(lab,answer)['passed'])

    def test_native_private_precision_and_finite_types_remain_enforced(self):
        with tempfile.TemporaryDirectory() as folder:
            lab=api.create_lab(seed=3,difficulty='L1',output_dir=folder);truth=lab.truth()
            answer=dict(model_family='isolated_collision',recovery_coefficient=truth['e0'],external_impulse_n_s=0.,measurement_assessment={'anomaly_detected':False,'affected_readings':[]})
            self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
            for value in (True,'0.5',float('nan'),float('inf'),None):
                wrong=dict(answer,recovery_coefficient=value)
                self.assertFalse(api.evaluate_episode(lab,wrong)['valid'])
            wrong=dict(answer,recovery_coefficient=truth['e0']+max(.05,.1*truth['e0'])+.01)
            self.assertFalse(api.evaluate_episode(lab,wrong)['passed'])

if __name__=='__main__':unittest.main()
