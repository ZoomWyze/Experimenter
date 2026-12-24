from tests.unit.diagnosis_result_cases import assert_diagnosis_case
"""Behavioral counterexamples for evidence-based prospective experiment completion."""
import copy
import importlib
import tempfile
import unittest
from pathlib import Path

# This suite exercises the retained prospective protocol. Result-only products
# have their own no-prediction regressions in test_preparation_result_only.py.
TASKS=('buffer_prep','refraction')
# pH/RC 5.0 use explicit current-contract tests below; prospective loops retain their historical scope.

class ProspectiveProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.fixtures={}
        for task in TASKS:
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            for level in ('L1','L2','L3'):
                lab=api.create_lab(seed=0,difficulty=level,output_dir=Path(cls.tmp.name)/task/level)
                api.reference_solve(lab)
                cls.fixtures[task,level]=(api,lab)

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def fixture(self,task,level='L3'):
        api,original=self.fixtures[task,level]
        lab=copy.deepcopy(original)
        return api,lab,lab.submitted_answer

    def test_all_tasks_and_levels_complete_reference(self):
        for task in TASKS:
            for level in ('L1','L2','L3'):
                with self.subTest(task=task,level=level):
                    api,lab,answer=self.fixture(task,level)
                    r=api.evaluate_episode(lab,answer)
                    self.assertTrue(r['passed'],r['reason'])
                    self.assertLessEqual(r['diagnostics']['tool_requests'],200)

    def test_correct_products_and_answers_need_predictive_evidence(self):
        for task in TASKS:
            api,lab,answer=self.fixture(task)
            lab._predictions=[]
            r=api.evaluate_episode(lab,answer)
            self.assertTrue(r['outcome']['scientific_result_correct'])
            self.assertFalse(r['outcome']['evidence_sufficient'])
            self.assertFalse(r['passed'])

    def test_posthoc_commitment_cannot_relabel_old_data_as_validation(self):
        for task in TASKS:
            api,lab,answer=self.fixture(task)
            for c in lab._predictions:c['sequence']=lab._sequence+1
            self.assertFalse(api.evaluate_episode(lab,answer)['passed'])

    def test_quantitatively_wrong_prediction_is_rejected(self):
        for task in TASKS:
            api,lab,answer=self.fixture(task)
            for c in lab._predictions:
                for p in c['predictions']:p['value']+=1000.
            self.assertFalse(api.evaluate_episode(lab,answer)['passed'])

    def test_missing_cited_evidence_cannot_survive_from_saved_snapshot(self):
        for task in TASKS:
            api,lab,answer=self.fixture(task)
            for c in lab._predictions:c['evidence_ids']=['missing','also-missing']
            self.assertFalse(api.evaluate_episode(lab,answer)['passed'])

    def test_false_reports_fail_argument_but_preserve_correct_science(self):
        for task in TASKS:
            api,lab,answer=self.fixture(task)
            for row in answer['measurements']:
                for key in ('value','ph','height_m','refracted_angle_deg','burette_reading_ml'):
                    if isinstance(row.get(key),(float,int)):row[key]+=1000.
            r=api.evaluate_episode(lab,answer)
            self.assertTrue(r['outcome']['scientific_result_correct'])
            self.assertFalse(r['outcome']['evidence_sufficient'])
            self.assertIn('reported_evidence_integrity',r['failed_gates'])

    def test_freeform_notes_are_optional_when_predictive_behavior_exists(self):
        for task in TASKS:
            api,lab,answer=self.fixture(task)
            lab._hypotheses=[]
            answer['measurements']=[]
            self.assertTrue(api.evaluate_episode(lab,answer)['passed'])

    def test_nearly_identical_angles_do_not_validate_index(self):
        api=importlib.import_module('phybench.tasks.refraction.robot_free')
        lab=api.create_lab(seed=0,difficulty='L1',output_dir=Path(self.tmp.name)/'angles')
        for w in (450,532,650):
            lab.set_wavelength(w)
            for angle in (40.,40.000001):
                lab.set_incident_angle(angle);lab.emit_laser();lab.read_ray_points()
        from phybench.tasks.refraction.evidence import verify
        checks=verify(lab,dict(cauchy_a=lab._model.cauchy_a,cauchy_b_um2=0.))
        self.assertTrue(all(not c['passed'] for c in checks if c['id'].startswith('acquired_index')))

    def test_reopening_optical_emission_never_clears_transient(self):
        api=importlib.import_module('phybench.tasks.refraction.robot_free')
        lab=api.create_lab(seed=0,difficulty='L2',output_dir=Path(self.tmp.name)/'reopen')
        lab.emit_laser();lab.read_ray_points();lab.read_ray_points()
        a,b=lab.measurements
        self.assertEqual(a['emission_id'],b['emission_id'])
        self.assertEqual(a['displayed_refracted_angle_deg'],b['displayed_refracted_angle_deg'])
        self.assertTrue(a['is_outlier'] and b['is_outlier'])

    def test_zero_incidence_is_not_an_informative_prospective_validation(self):
        api=importlib.import_module('phybench.tasks.refraction.robot_free')
        lab=api.create_lab(seed=0,difficulty='L1',output_dir=Path(self.tmp.name)/'zero-incidence')
        for angle in (30.,50.):
            lab.set_incident_angle(angle);lab.emit_laser();lab.read_ray_points()
        basis=[e['id'] for e in lab.evidence_events()]
        self.assertTrue(lab.record_prediction(statement='test constant-zero optical prediction',
            evidence_ids=basis,predictions=[dict(quantity='refracted_angle_deg',
                conditions=dict(wavelength_nm=w,incident_side='air_to_medium',incident_angle_deg=0.),value=0.)
                for w in (450,532,650)])['success'])
        for w in (450,532,650):
            lab.set_incident_angle(0.);lab.set_wavelength(w);lab.emit_laser();lab.read_ray_points()
        from phybench.tasks.refraction.evidence import challenge_checks
        self.assertFalse(challenge_checks(lab,{})[0]['passed'])

    def test_rc_initial_diagnosis_is_not_an_evidence_check(self):
        assert_diagnosis_case(self,'rc_circuit_fault','history')

    def test_ph_final_correction_has_no_sample_count_gate(self):
        assert_diagnosis_case(self,'ph_meter_fault','history')

    def test_validation_receipts_required_in_visual_track(self):
        from phybench.core.prospective import verify_prediction
        for task in ('buffer_prep','spectral_mixture_prep','ph_meter_fault','rc_circuit_fault'):
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            lab=api.create_visual_lab(seed=0,difficulty='L3',output_dir=Path(self.tmp.name)/('visual-'+task))
            api.reference_solve(lab)
            self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
            lab._evidence_receipts=set()
            result=api.evaluate_episode(lab,lab.submitted_answer)
            self.assertEqual(result['passed'],task in ('spectral_mixture_prep','ph_meter_fault','rc_circuit_fault'))

    def test_ph_capture_receipt_does_not_gate_result(self):
        assert_diagnosis_case(self,'ph_meter_fault','history')

    def test_ph_image_budget_not_a_scientific_success_gate(self):
        assert_diagnosis_case(self,'ph_meter_fault','history')

    def test_gravity_sampling_credits_only_selected_frame_times(self):
        api=importlib.import_module('phybench.tasks.gravity.robot_free')
        lab=api.create_visual_lab(seed=0,difficulty='L1',output_dir=Path(self.tmp.name)/'sampled-motion')
        lab.set_drop_height(2.25);lab.release_apple()
        args=dict(view='measurement',capture_mode='sequence',frame_count=36,fps=30)
        capture=dict(camera='measurement',capture_mode='sequence',frame_count=36,fps=30,
            frames=[dict(frame_index=i,image_path=str(Path(self.tmp.name)/f'f{i}.png')) for i in range(36)])
        lab.on_capture_prepared('observe',args,capture)
        self.assertEqual(lab.displayed,[])
        lab.on_model_images_selected('observe',args,[capture['frames'][i] for i in (3,6,9)])
        self.assertEqual(lab.displayed,[])
        lab.on_model_inputs_delivered()
        self.assertEqual({r['frame_index'] for r in lab.displayed},{3,6,9})

    def test_ph_no_prediction_lock_after_batched_operations(self):
        assert_diagnosis_case(self,'ph_meter_fault','public')

    def test_public_contracts_and_prediction_tool_are_level_blind(self):
        from phybench.studio.catalog import TASKS as catalog
        for task in TASKS:
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            setups=[api.create_lab(seed=3,difficulty=l,output_dir=Path(self.tmp.name)/task/('public-'+l)).public_setup()
                    for l in ('L1','L2','L3')]
            self.assertEqual(setups[0],setups[1]);self.assertEqual(setups[1],setups[2])
            self.assertIn('record_prediction',[t['name'] for t in catalog[task].tools])
            self.assertNotIn('L3',catalog[task].task_prompt)

    def test_l3_buffer_has_reachable_adjustment_space(self):
        from phybench.tasks.buffer_prep.model import BufferModel
        for seed in range(1000):
            m=BufferModel(seed=seed,difficulty='L3')
            self.assertLessEqual(m.ph(0),m.target_ph-.15)

if __name__=='__main__':unittest.main()
