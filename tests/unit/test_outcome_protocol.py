from tests.unit.diagnosis_result_cases import assert_diagnosis_case
"""Outcome-pilot behavioral contracts; display oracles do not prove pixel reading."""
import copy
import importlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from phybench.core import outcomes, scoring
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import TASKS, system_instructions_for, SYSTEM_INSTRUCTIONS
from tools.evaluation.run_numerical_model import numeric_task

PILOTS=('buffer_prep','spectral_mixture_prep','refraction','ph_meter_fault','rc_circuit_fault')


class OutcomeProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.fixtures={}

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def fixture(self,task,level='L3',seed=0):
        key=task,level,seed
        if key not in self.fixtures:
            p=get_robot_free_plugin(task)
            lab=p.create_lab(seed=seed,output_dir=Path(self.tmp.name)/task/level/str(seed),difficulty=level)
            p.reference_solve(lab)
            self.assertTrue(p.evaluate_episode(lab,lab.submitted_answer)['passed'])
            self.fixtures[key]=p,lab
        p,lab=self.fixtures[key]
        return p,copy.deepcopy(lab),copy.deepcopy(lab.submitted_answer)

    def test_correct_results_need_no_hypotheses_or_measurement_reports(self):
        for task in PILOTS:
            for level in ('L1','L2','L3'):
                with self.subTest(task=task,level=level):
                    p,lab,answer=self.fixture(task,level)
                    lab._hypotheses=[]
                    lab._transcript=[r for r in lab._transcript if r.get('name')!='state_hypothesis']
                    answer['measurements']=[]
                    result=p.evaluate_episode(lab,answer)
                    self.assertTrue(result['passed'],result['reason'])
                    self.assertEqual(result['hard_gates'],[])
                    self.assertEqual(result['score_weights'],{})
                    self.assertEqual(result['score'],1.)
                    self.assertIsNone(result['diagnostics'].get('reading_accuracy'))

    def test_omitted_and_false_evidence_have_distinct_diagnostics(self):
        for task in PILOTS:
            p,lab,answer=self.fixture(task)
            original=p.evaluate_episode(lab,answer)
            if original['evaluation_protocol']=='scientific-result-only-v1':
                answer['measurements']=[{'wrong':'ungraded'}]
                self.assertTrue(p.evaluate_episode(lab,answer)['passed'])
                self.assertIsNone(original['outcome']['evidence_sufficient'])
                continue
            self.assertGreater(original['diagnostics']['reading_accuracy'],.8)
            row=answer['measurements'][0]
            key=next(k for k in ('value','ph','height_m','refracted_angle_deg') if k in row)
            row[key]=123456.
            result=p.evaluate_episode(lab,answer)
            self.assertTrue(result['passed'])
            self.assertEqual(result['diagnostics']['status'],'inconsistent')
            self.assertFalse(result['diagnostics']['evidence_integrity'])
            self.assertLess(result['diagnostics']['reading_accuracy'],original['diagnostics']['reading_accuracy'])

    def test_wrong_outcomes_fail_despite_complete_evidence(self):
        changes={'gravity':{'gravity_constant':True},'refraction':{'cauchy_a':20.},
                 'ph_meter_fault':{'response_coefficients':[7.,5.,0.]},'rc_circuit_fault':{'capacitance_uf':1.}}
        for task in PILOTS:
            p,lab,answer=self.fixture(task)
            if task=='buffer_prep':lab._beakers[-1]['delivered_ml']=0.
            elif task=='spectral_mixture_prep':lab.batch_amount[0]=0.
            else:answer.update(changes[task])
            r=p.evaluate_episode(lab,answer)
            self.assertFalse(r['passed'])
            self.assertEqual(r['score'],0.)
            self.assertTrue(r['failed_gates'])

    def test_level_specific_evidence_keeps_science_and_public_contract_invariant(self):
        for task in PILOTS:
            p,lab,answer=self.fixture(task)
            before=p.evaluate_episode(lab,answer)['outcome']['scientific_result_correct']
            public=lab.public_setup()
            lab._difficulty='L1'
            self.assertEqual(before,p.evaluate_episode(lab,answer)['outcome']['scientific_result_correct'])
            self.assertEqual(public,lab.public_setup())

    def test_invalid_submissions_and_budget_exhaustion(self):
        for task in PILOTS:
            p,lab,answer=self.fixture(task)
            for empty in (None,{}, {'measurements':[]}):
                self.assertFalse(p.evaluate_episode(lab,empty)['passed'])
            lab._transcript.extend({'type':'tool_call','name':'help','sequence':10000+i,'arguments':{}}
                                   for i in range(201))
            self.assertIn('request_budget',p.evaluate_episode(lab,answer)['failed_gates'])
            json.dumps(p.evaluate_episode(lab,answer),allow_nan=False)

    def test_protocol_prompt_and_tool_schema_match_both_entry_points(self):
        self.assertEqual(system_instructions_for(TASKS['titration']),SYSTEM_INSTRUCTIONS)
        for task in PILOTS:
            _,lab,_=self.fixture(task)
            lab._submitted_answer=None
            numerical=numeric_task(task,lab)
            self.assertEqual(system_instructions_for(numerical),system_instructions_for(TASKS[task]))
            if task in ('spectral_mixture_prep','ph_meter_fault','rc_circuit_fault'):
                self.assertIn('Success depends only',system_instructions_for(TASKS[task]))
                continue
            self.assertIn('No hypothesis-tool call or forced hypothesis revision',system_instructions_for(TASKS[task]))
            self.assertIn('acquired-evidence criteria',system_instructions_for(TASKS[task]))
            for contract in (numerical,TASKS[task]):
                tools={t['name']:t for t in contract.tools}
                self.assertNotIn('commit_prediction',tools)
                required=tools['submit']['parameters']['required']
                self.assertNotIn('measurements',required)
                if task == 'gravity':
                    self.assertIn('reasoning', required)
                else:
                    self.assertNotIn('reasoning',required)
                self.assertNotIn('0.70',contract.task_prompt)

    def test_submitted_product_identity_and_actual_state(self):
        for task,key in (('buffer_prep','beaker_id'),('spectral_mixture_prep','batch_revision')):
            p,lab,answer=self.fixture(task)
            for value in (-1,True,9999,float('nan')):
                changed=dict(answer,**{key:value})
                self.assertFalse(p.evaluate_episode(lab,changed)['passed'])
            if task=='spectral_mixture_prep':
                lab.batch_mixed=False
                self.assertIn('homogeneous_batch',p.evaluate_episode(lab,answer)['failed_gates'])
                lab.batch_mixed=True
                lab.batch_volume=49.
                self.assertIn('retained_volume',p.evaluate_episode(lab,answer)['failed_gates'])

    def test_simple_labs_freeze_at_submit_and_copy_mutable_input(self):
        for task in PILOTS:
            p,lab,answer=self.fixture(task)
            saved=copy.deepcopy(lab.submitted_answer)
            answer.get('measurements',[]).clear()
            self.assertEqual(saved,lab.submitted_answer)
            try:reply=lab.state_hypothesis('late change')
            except ValueError:reply={'success':False}
            self.assertFalse(reply['success'])
            self.assertEqual(saved,lab.submitted_answer)

    def test_rc_original_truth_and_actual_repair_state(self):
        assert_diagnosis_case(self,'rc_circuit_fault','terminal')

    def test_malformed_optional_reports_fail_evidence_and_remain_json_safe(self):
        for task in PILOTS:
            p,lab,answer=self.fixture(task)
            for rows in ({'not':'a list'}, [None], [{'instrument':{},'value':1e308}]):
                changed=dict(answer,measurements=rows)
                result=p.evaluate_episode(lab,changed)
                self.assertTrue(result['outcome']['scientific_result_correct'])
                if result['evaluation_protocol']=='scientific-result-only-v1':
                    self.assertIsNone(result['outcome']['evidence_sufficient'])
                    self.assertTrue(result['passed'])
                    json.dumps(result,allow_nan=False)
                    continue
                self.assertFalse(result['outcome']['evidence_sufficient'])
                self.assertFalse(result['passed'])
                self.assertIn('reported_evidence_integrity',result['failed_gates'])
                self.assertFalse(result['diagnostics']['evidence_integrity'])
                json.dumps(result,allow_nan=False)
        p,lab,answer=self.fixture('ph_meter_fault')
        answer['response_coefficients']=[7.,1e-320,0.]
        result=p.evaluate_episode(lab,answer)
        self.assertFalse(result['passed'])
        json.dumps(result,allow_nan=False)

    def test_auxiliary_function_metrics_do_not_control_success(self):
        p,lab,answer=self.fixture('refraction')
        result=p.evaluate_episode(lab,answer)
        self.assertEqual(result['diagnostics']['heldout_rays']['queries'],24)
        p,lab,answer=self.fixture('rc_circuit_fault')
        result=p.evaluate_episode(lab,answer)
        self.assertIn('actual_healthy_circuit',{r['id'] for r in result['outcome']['checks']})

    def test_tir_reports_are_matched_as_categorical_observations(self):
        from phybench.tasks.refraction.robot_free import create_lab,reference_solve
        from phybench.tasks.refraction.evaluator import evaluate_episode
        with tempfile.TemporaryDirectory() as folder:
            lab=create_lab(seed=0,difficulty='L3',output_dir=folder)
            lab.set_incident_side('medium_to_air');lab.set_incident_angle(75.)
            lab.set_wavelength(650);lab.emit_laser();lab.read_ray_points()
            reference_solve(lab)
            answer=dict(lab.submitted_answer,measurements=[{'wavelength_nm':650,
                'incident_angle_deg':75.,'incident_side':'medium_to_air','refracted_angle_deg':None}])
            result=evaluate_episode(lab,answer)
            self.assertTrue(result['passed'])
            self.assertTrue(result['diagnostics']['evidence_integrity'])
            answer['measurements'][0]['total_internal_reflection']=False
            self.assertFalse(evaluate_episode(lab,answer)['diagnostics']['evidence_integrity'])
            answer['measurements'][0]['total_internal_reflection']=True
            answer['measurements']*=2
            self.assertFalse(evaluate_episode(lab,answer)['diagnostics']['evidence_integrity'])


class PairedConditionTests(unittest.TestCase):
    def test_buffer_same_actions_preserve_chemistry_delivery_and_normal_noise(self):
        from phybench.tasks.buffer_prep.robot_free import create_lab
        with tempfile.TemporaryDirectory() as tmp:
            for seed in range(20):
                a,b=[create_lab(seed=seed,difficulty=l,output_dir=tmp) for l in ('L1','L2')]
                for lab in (a,b):
                    lab.prepare_beaker()
                    for _ in range(20):lab.add_titrant(.5);lab.settle()
                self.assertEqual(a._model._delivery_bias,b._model._delivery_bias)
                for x,y in zip(a.beakers[0]['readings'],b.beakers[0]['readings']):
                    for key in ('delivered_ml','ph_true','burette_reading_ml'):self.assertEqual(x[key],y[key])
                    if (0,y['addition'])!=b._model._transient_key:self.assertEqual(x['ph_display'],y['ph_display'])

    def test_other_models_pair_under_same_action_sequences(self):
        from phybench.tasks.ph_meter_fault.model import PhMeterFaultModel,SOLUTIONS
        from phybench.tasks.spectral_mixture_prep.model import SpectralModel
        from phybench.tasks.rc_circuit_fault.model import RCModel
        from phybench.tasks.gravity.model import GravityModel
        for seed in range(40):
            a,b=[PhMeterFaultModel(seed=seed,difficulty=l) for l in ('L1','L2')]
            self.assertEqual((a.offset,a.slope,a.sample_ph),(b.offset,b.slope,b.sample_ph))
            for s in SOLUTIONS:
                for i in range(3):
                    self.assertEqual(a.response(a.true_ph(s)),b.response(b.true_ph(s)))
            a,b=[SpectralModel(seed,l) for l in ('L1','L2')]
            for key in ('stocks','response','blank'):np.testing.assert_array_equal(getattr(a,key),getattr(b,key))
            self.assertEqual(a.dispenser_gain,b.dispenser_gain)
            a.absorbance([.1,.2],450);b.absorbance([.1,.2],450,suspect=True)
            self.assertEqual(a.absorbance([.1,.2],550),b.absorbance([.1,.2],550))
            a,b=[RCModel(seed,l) for l in ('L1','L2')]
            self.assertEqual(a.initial,b.initial)
            self.assertEqual(a.source_gain,b.source_gain)
            a.voltage_display(1.);b.voltage_display(1.,suspect=True)
            self.assertEqual(a.initial,b.initial)
            a,b=[GravityModel(seed=seed,difficulty=l) for l in ('L1','L2')]
            self.assertEqual(a.simulate_drop(2.25),b.simulate_drop(2.25))

    def test_gravity_structural_screen_and_query_domain(self):
        from phybench.tasks.gravity.model import GravityModel
        from phybench.tasks.gravity.robot_free import create_lab
        from phybench.tasks.gravity.validation import verification_queries
        for seed in range(100):
            m=GravityModel(seed=seed,difficulty='L3')
            self.assertEqual(m.parameters.model_family,'time_varying')
            self.assertGreater(m.structural_gap_rms_m,.022)
            self.assertLess(m.longest_fall_s(),35/30)
        with tempfile.TemporaryDirectory() as tmp:
            lab=create_lab(seed=0,output_dir=tmp)
            lab.set_drop_height(1.25);lab.release_apple()
            a=verification_queries(lab)
            self.assertEqual(a,verification_queries(lab))
            self.assertEqual(len(a),253)
            self.assertTrue(all(abs(h-1.25)>1e-8 and 0<=y<=h for h,t,y in a))

if __name__=='__main__':unittest.main()
