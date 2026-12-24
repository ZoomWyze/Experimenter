"""Gravity 6.1: localized diagnosis and observable, paired clock disturbance."""
import copy
import json
import tempfile
import unittest
from phybench.tasks.gravity import robot_free as api
from phybench.tasks.gravity.evaluator import verify_outcome
from phybench.tasks.gravity.contract import TASK_PROMPT, SUBMISSION_CONTRACT
from phybench.tasks.gravity.spec import TASK

class GravityMeasurementDiagnosisTests(unittest.TestCase):
    def test_endpoint_shortcut_fails_and_errors_are_visible_across_seeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            for seed in range(100):
                for level, ideal in [('L2','L1'),('L4','L3')]:
                    for height in (.55, 1.25, 2.25):
                        lab=api.create_lab(seed=seed,difficulty=level,output_dir=tmp)
                        paired=api.create_lab(seed=seed,difficulty=ideal,output_dir=tmp)
                        for x in (lab,paired): x.set_drop_height(height);x.release_apple()
                        self.assertEqual(lab._drops[0]['trajectory'],paired._drops[0]['trajectory'])
                        offsets=lab._drops[0]['timer_error_offsets_s']
                        self.assertIn(sum(v!=0 for v in offsets),(3,4))
                        for value in offsets:
                            if value:self.assertTrue(.060<=abs(value)<=.090)
                        observed=lab.read_trajectory()['observation']
                        normal=paired.read_trajectory()['observation']
                        self.assertGreaterEqual(abs(observed['t_s'][-1]-normal['t_s'][-1]),.059)
                        if level=='L2':
                            estimate=2*height/observed['t_s'][-1]**2
                            self.assertGreater(abs(estimate/lab._model.parameters.base_g_m_s2-1),.02)
                        self.assertEqual(observed,lab.read_trajectory()['observation'])

    def test_diagnosis_rejects_missing_generic_fabricated_and_wrong_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            for level in ('L2','L4'):
                lab=api.create_lab(seed=17,difficulty=level,output_dir=tmp)
                api.reference_solve(lab)
                answer=lab.submitted_answer
                self.assertTrue(verify_outcome(lab,answer)['passed'])
                bad_reports=[None, {}, {'anomaly_detected':True,'affected_readings':[]},
                             {'anomaly_detected':False,'affected_readings':[]}]
                for bad_entry in (
                    {'observation': {'drop_id': 'foreign', 'frame_index': 0}, 'quantity': 'time_s'},
                    {'observation': {'drop_id': answer['measurement_assessment']['affected_readings'][0]['observation']['drop_id'], 'frame_index': 0}, 'quantity': 'time_s'},
                    {'observation': {'drop_id': answer['measurement_assessment']['affected_readings'][0]['observation']['drop_id'], 'frame_index': True}, 'quantity': 'time_s'},
                    {'observation': answer['measurement_assessment']['affected_readings'][0]['observation'], 'quantity': 'height_m'},
                ):
                    report=copy.deepcopy(answer['measurement_assessment'])
                    report['affected_readings'][0]=bad_entry;bad_reports.append(report)
                for report in bad_reports:
                    a=copy.deepcopy(answer);a['measurement_assessment']=report
                    r=verify_outcome(lab,a)
                    self.assertFalse(r['passed'],report)
                    if r['valid']:
                        self.assertTrue(r['diagnostics']['motion_result_correct'])
                        self.assertIn('measurement_diagnosis',r['failed_gates'])
                    else:
                        self.assertIn('valid_submission',r['failed_gates'])
                # Partial localization must fail under the unified complete-localization contract.
                a=copy.deepcopy(answer);a['measurement_assessment']['affected_readings']=a['measurement_assessment']['affected_readings'][:1]
                self.assertFalse(verify_outcome(lab,a)['passed'])
                self.assertEqual(lab.hypotheses,[])

    def test_repeated_acquisitions_offer_normal_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            for level in ('L2','L4'):
                for seed in range(30):
                    lab=api.create_lab(seed=seed,difficulty=level,output_dir=tmp)
                    for _ in range(20):lab.set_drop_height(2.25);lab.release_apple()
                    self.assertTrue(any(not any(d['timer_error_offsets_s']) for d in lab._drops))

    def test_public_inputs_are_level_blind_and_hide_scoring_thresholds(self):
        from phybench.studio.catalog import system_instructions_for, get_task_config
        from tools.evaluation.run_numerical_model import numeric_task
        with tempfile.TemporaryDirectory() as tmp:
            public=[]
            for level in TASK.metadata['difficulties']:
                lab=api.create_lab(seed=0,difficulty=level,output_dir=tmp)
                public.append(lab.public_setup())
                task=numeric_task('gravity',lab)
                blob=json.dumps([task.task_prompt,list(task.tools),system_instructions_for(task),public[-1]])
                for banned in ('2 percent','relative error <=','0.025','0.020','measurement_diagnosis','L2','L4','60 ms'):
                    self.assertNotIn(banned,blob)
                self.assertEqual(task.task_prompt,get_task_config('gravity').task_prompt)
            self.assertTrue(all(p==public[0] for p in public))
        self.assertNotIn('gate',TASK_PROMPT+SUBMISSION_CONTRACT)

    def test_ideal_levels_do_not_accept_false_positive_diagnosis(self):
        with tempfile.TemporaryDirectory() as tmp:
            for level in ('L1','L3'):
                lab=api.create_lab(seed=2,difficulty=level,output_dir=tmp);api.reference_solve(lab)
                a=lab.submitted_answer;self.assertTrue(verify_outcome(lab,a)['passed'])
                a['measurement_assessment']['anomaly_detected']=True
                self.assertFalse(verify_outcome(lab,a)['passed'])

if __name__=='__main__':unittest.main()
