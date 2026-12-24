"""Result-only acceptance and level-blind public entry points for gravity 6.1."""
import copy
import json
import tempfile
import unittest
from unittest.mock import MagicMock
import numpy as np
from phybench.tasks.gravity import robot_free as api
from phybench.tasks.gravity.evaluator import verify_outcome
from phybench.tasks.gravity.isaac_scene import GravityIsaacScene
from phybench.tasks.gravity.display import clock_reading_s
from phybench.studio.catalog import system_instructions_for, TASKS
STUDIO = TASKS['gravity']

LEVELS=('L1','L2','L3','L4')


def correct_answer(lab):
    """Privileged unit fixture, intentionally independent of acquisition history."""
    p=lab._model.parameters
    if p.slope_m_s3:
        answer=dict(gravity_constant=False,g_unit='m/s^2',fit_coefficients=[p.base_g_m_s2,p.slope_m_s3,p.curvature_m_s4])
    else:
        answer=dict(gravity_constant=True,g_unit='m/s^2',g_estimate_m_s2=p.base_g_m_s2)
    answer['measurement_assessment']={'anomaly_detected':lab.difficulty in ('L2','L4'),
                                      'affected_readings':([{'observation':{'drop_id':'fixture','frame_index':0},'quantity':'time_s'}]
                                                           if lab.difficulty in ('L2','L4') else [])}
    return answer


class GravityResultOnlyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
    def lab(self,level='L1',seed=0,factory=api.create_lab):
        return factory(seed=seed,difficulty=level,output_dir=self.tmp.name)
    def test_correct_final_result_passes_without_measurements_or_notes(self):
        for factory in (api.create_lab,api.create_visual_lab):
            for level in LEVELS:
                lab=self.lab(level,factory=factory)
                answer=correct_answer(lab)
                if level in ('L2','L4'):
                    api.reference_solve(lab)
                    answer=lab.submitted_answer
                else:
                    self.assertTrue(lab.submit(**answer)['success'])
                r=api.evaluate_episode(lab,answer)
                self.assertTrue(r['passed'],r['reason'])
                self.assertEqual(r['score'],1.0)
                self.assertIsNone(r['outcome']['evidence_sufficient'])
                self.assertEqual(r['outcome']['evidence_status'],'not_assessed')
                self.assertEqual(bool(lab.displayed),level in ('L2','L4'))
    def test_optional_malformed_diagnostics_never_change_success(self):
        for level in LEVELS:
            lab=self.lab(level);api.reference_solve(lab);a=lab.submitted_answer
            a.update(measurements={'bad':'report'},estimation_drop_ids=[999],validation_drop_ids=None,
                     anomalous_readings=[None],comparison_drop_ids='foreign',reasoning=False,
                     conclusion=None,fit_time_range_s=[.1,.10001],reading_corrections={'bad':True})
            self.assertTrue(api.evaluate_episode(lab,a)['passed'])
    def test_wrong_result_fails_despite_full_acquisition(self):
        for level in LEVELS:
            lab=self.lab(level);api.reference_solve(lab)
            a=correct_answer(lab)
            if a['gravity_constant']:a['g_estimate_m_s2']*=1.10
            else:a['fit_coefficients']=[9.8,0.]
            r=api.evaluate_episode(lab,a)
            self.assertFalse(r['passed']);self.assertFalse(r['outcome']['scientific_result_correct'])
    def test_constancy_cannot_select_a_weaker_branch(self):
        for level in LEVELS:
            lab=self.lab(level)
            answer=(dict(gravity_constant=False,g_unit='m/s^2',fit_coefficients=[lab._model.parameters.base_g_m_s2,0.])
                    if level in ('L1','L2') else dict(gravity_constant=True,g_unit='m/s^2',g_estimate_m_s2=9.8))
            self.assertIn('gravity_conclusion',api.evaluate_episode(lab,answer)['failed_gates'])
    def test_required_numeric_types_and_units(self):
        for level,field in [('L1','g_estimate_m_s2'),('L3','fit_coefficients')]:
            lab=self.lab(level)
            for value in (True,'9.8',float('nan'),float('inf'),10**400):
                a=correct_answer(lab);a[field]=[value,1.] if field=='fit_coefficients' else value
                r=api.evaluate_episode(lab,a);self.assertFalse(r['valid'])
                json.dumps(r,allow_nan=False)
            a=correct_answer(lab);a['g_unit']='cm/s^2';self.assertFalse(api.evaluate_episode(lab,a)['valid'])
    def test_budget_preserves_scientific_correctness(self):
        lab=self.lab('L3');a=correct_answer(lab)
        for _ in range(201):lab.help()
        r=api.evaluate_episode(lab,a)
        self.assertFalse(r['passed']);self.assertTrue(r['outcome']['scientific_result_correct'])
        self.assertFalse(r['outcome']['budget_compliant'])
    def test_frozen_answer_copies_coefficients_and_closes_apparatus(self):
        lab=self.lab('L3');a=correct_answer(lab);lab.submit(**a)
        a['fit_coefficients'][0]+=999
        self.assertNotEqual(a['fit_coefficients'],lab.submitted_answer['fit_coefficients'])
        with self.assertRaises(ValueError):lab.set_drop_height(2.)
    def test_constant_tolerance_is_not_secretly_tightened_by_observations(self):
        lab=self.lab();a=correct_answer(lab);a['g_estimate_m_s2']*=1.02
        self.assertTrue(api.evaluate_episode(lab,a)['passed'])
        a['g_estimate_m_s2']*=1.00001;self.assertFalse(api.evaluate_episode(lab,a)['passed'])
    def test_public_contract_and_new_protocol_prompt_match_both_tracks(self):
        from tools.evaluation.run_numerical_model import numeric_task
        public=[self.lab(l).public_setup() for l in LEVELS]
        self.assertTrue(all(p==public[0] for p in public))
        numeric=numeric_task('gravity',self.lab())
        self.assertEqual(numeric.task_prompt,STUDIO.task_prompt)
        for task in (numeric,STUDIO):
            tools={t['name']:t for t in task.tools}
            self.assertNotIn('record_prediction',tools)
            required=tools['submit']['parameters']['required']
            self.assertEqual([key for key in required if key!='decision_summary'],['gravity_constant','g_unit','observation_review'])
            prompt=system_instructions_for(task)
            self.assertIn('Choose your own experiments',prompt)
            self.assertNotIn('weighted score',prompt)
        self.assertEqual(system_instructions_for(numeric),system_instructions_for(STUDIO))
    def test_capture_is_bound_to_prepared_release_when_delivery_is_delayed(self):
        lab=self.lab(factory=api.create_visual_lab)
        lab.set_drop_height(2.25);lab.release_apple()
        args=dict(view='measurement',capture_mode='sequence',frame_count=36,fps=30)
        out=lab.observe(**args)['observation']
        first=lab._drops[-1]['drop_id']
        lab.on_capture_prepared('observe',args,out)
        lab.release_apple()
        lab.on_model_images_selected('observe',args,[{'image_path':'fake.png'}])
        self.assertFalse(lab.displayed)
        self.assertNotEqual(first,lab._drops[-1]['drop_id'])
    def test_numerical_visual_and_scene_clock_share_event_errors(self):
        for level in LEVELS:
            numeric=self.lab(level);visual=self.lab(level,factory=api.create_visual_lab)
            for lab in (numeric,visual):lab.set_drop_height(2.25);lab.release_apple()
            n=numeric.read_trajectory()['observation']
            args=dict(view='measurement',capture_mode='sequence',frame_count=36,fps=30)
            out=visual.observe(**args)['observation'];visual.on_capture_succeeded('observe',args,out)
            self.assertEqual(n['t_s'],[r['time_s'] for r in visual.displayed])
            self.assertEqual(n['height_m'],[r['height_m'] for r in visual.displayed])
            scene=GravityIsaacScene(MagicMock());scene.sync(visual.scene_state())
            scene._set_timer_display=MagicMock()
            duration=visual._drops[-1]['trajectory']['duration_s']
            for i,row in enumerate(visual.displayed):
                scene.capture_at(min(i/30,duration))
                self.assertEqual(scene._set_timer_display.call_args.args[0],row['time_s'])


class GravityReferenceTests(unittest.TestCase):
    def test_all_four_levels_both_display_tracks_and_independent_strategy(self):
        with tempfile.TemporaryDirectory() as tmp:
            for factory in (api.create_lab,api.create_visual_lab):
                for level in LEVELS:
                    for seed in range(30):
                        with self.subTest(track=factory.__name__,level=level,seed=seed):
                            lab=factory(seed=seed,difficulty=level,output_dir=tmp)
                            api.reference_solve(lab,alternative=seed>=20)
                            r=api.evaluate_episode(lab,lab.submitted_answer)
                            self.assertTrue(r['passed'],r['outcome'])
                            self.assertLessEqual(r['diagnostics']['tool_requests'],200)
                            self.assertEqual(r['passed'],r['outcome']['complete_task_success'])
                            self.assertEqual(r['passed'],r['outcome']['success'])
                            json.dumps(r,allow_nan=False)

if __name__=='__main__':unittest.main()
