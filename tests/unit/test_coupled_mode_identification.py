"""Independent science, required reliability and public-interface regressions."""
import unittest,tempfile,copy
from unittest.mock import patch
from phybench.tasks.coupled_mode_identification.contract import KEYS
from phybench.tasks.coupled_mode_identification.inverse import values
from pathlib import Path
import numpy as np
from phybench.tasks.coupled_mode_identification import robot_free as task
class ContractTests(unittest.TestCase):
    def make_lab(self,level='L1',visual=False):
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        return (task.create_visual_lab if visual else task.create_lab)(seed=7,difficulty=level,output_dir=Path(directory.name))
    def test_public_setup_and_display_only_anomaly(self):
        labs=[self.make_lab(x) for x in ('L1','L2','L3','L4')]
        self.assertEqual(labs[0].public_setup(),labs[1].public_setup())
        self.assertEqual(labs[2].public_setup(),labs[3].public_setup())
        self.assertEqual(labs[0].truth(),labs[1].truth())
        self.assertEqual(labs[2].truth(),labs[3].truth())

    def test_anomaly_report_contract_is_level_blind_and_public(self):
        from phybench.studio.catalog import system_instructions_for, TASKS
        studio=TASKS['coupled_mode_identification']
        numeric=type('TaskView',(),{'task_id':studio.task_id})
        self.assertEqual(system_instructions_for(numeric),system_instructions_for(studio))
        submit=next(t for t in studio.tools if t['name']=='submit')
        self.assertIn('observation_review',submit['parameters']['properties'])
        self.assertNotIn('measurement_assessment',submit['parameters']['properties'])
        public=studio.task_prompt+system_instructions_for(studio)
        self.assertNotIn('L2',public);self.assertNotIn('L4',public)
        self.assertNotIn('tolerance',public.lower());self.assertNotIn('anomaly is guaranteed',public.lower())
    def test_final_result_and_report_are_the_only_scientific_gates(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L1','L2','L3','L4'):
            with self.subTest(level=level):
                lab=self.make_lab(level);answer=truth_answer(lab)
                self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
                for notes in ([],None,{'incorrect':'optional'}):
                    result=task.evaluate_episode(lab,dict(answer,measurements=notes,reasoning=False))
                    self.assertTrue(result['passed'],result['reason'])
                    self.assertIsNone(result['outcome']['evidence_sufficient'])
                missing=copy.deepcopy(answer);missing.pop('measurement_assessment')
                self.assertFalse(task.evaluate_episode(lab,missing)['valid'])
                for key in KEYS:
                    bad=copy.deepcopy(answer);bad[key]=lab.truth()[key]*10+100
                    self.assertFalse(task.evaluate_episode(lab,bad)['passed'],key)
    def test_invalid_operations_preserve_state(self):
        lab=self.make_lab();before=lab.scene_state();self.assertFalse(lab.set_force(float('nan'))['success']);self.assertEqual(before,lab.scene_state())

    def test_passivity_reciprocity_and_decoupled_boundary(self):
        from phybench.tasks.coupled_mode_identification.model import CoupledModel,stiffness,response
        for seed in range(20):
            m=CoupledModel(seed,'L3');self.assertTrue(np.all(np.linalg.eigvalsh(stiffness(m.parameters))>0))
            a=response(m.parameters,1.3,0,.001);b=response(m.parameters,1.3,1,.001)
            self.assertAlmostEqual(abs(a[1]-b[0]),0,places=12)
        p=[18,21,7,0,8];a=response(p,1.2,0,.001);p[-1]=80;b=response(p,1.2,0,.001)
        np.testing.assert_allclose(a,b)

    def reference(self,level='L1',visual=False,defer=False,wrong_prediction=False):
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        lab=(task.create_visual_lab if visual else task.create_lab)(seed=7,difficulty=level,output_dir=Path(directory.name))
        submit=lab.submit;commit=lab.commit_prediction
        with patch.object(lab,'submit',side_effect=(lambda **kw:{'success':True}) if defer else submit):
            with patch.object(lab,'commit_prediction',side_effect=(lambda *args:commit(0.,0.,0.,0.)) if wrong_prediction else commit):
                answer=task.reference_solve(lab)
        return lab,answer
    def result_check(self,lab,answer,name):
        return next(c['passed'] for c in task.evaluate_episode(lab,answer)['outcome']['checks'] if c['id']==name)
    def test_reference_small_matrix(self):
        for seed in range(5):
            for level in ('L1','L2','L3','L4'):
                for visual in (False,True):
                    directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
                    lab=(task.create_visual_lab if visual else task.create_lab)(seed=seed,difficulty=level,output_dir=Path(directory.name))
                    answer=task.reference_solve(lab);r=task.evaluate_episode(lab,answer)
                    self.assertTrue(r['passed'],(seed,level,visual,r['outcome']))
                    self.assertEqual(r['score_components'],{});self.assertLessEqual(lab._calls,200)
    def test_science_evidence_independent_and_no_order_gate(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual):
                    lab=self.make_lab(level,visual);answer=truth_answer(lab)
                    result=task.evaluate_episode(lab,dict(answer,measurements=[],reasoning=False))
                    self.assertTrue(result['passed'],result['reason'])
                    self.assertIsNone(result['outcome']['evidence_sufficient'])
                    wrong=copy.deepcopy(answer);wrong['k1_n_m']*=10
                    self.assertFalse(task.evaluate_episode(lab,wrong)['outcome']['scientific_result_correct'])
    def test_anomaly_judgment_and_missing_review_are_rejected(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L2','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual):
                    lab=self.make_lab(level,visual)
                    for _ in range(3):self.assertTrue(lab.acquire()['success'])
                    answer=truth_answer(lab);self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
                    self.assertTrue(answer['measurement_assessment']['affected_readings'])
                    wrong=copy.deepcopy(answer);wrong['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
                    self.assertIn('measurement_diagnosis',task.evaluate_episode(lab,wrong)['failed_gates'])
                    omitted=copy.deepcopy(answer);omitted.pop('measurement_assessment')
                    self.assertFalse(task.evaluate_episode(lab,omitted)['valid'])
    def test_wrong_localization_fails_and_optional_receipts_do_not_gate(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.make_lab('L4',True)
        for _ in range(3):self.assertTrue(lab.acquire()['success'])
        answer=truth_answer(lab);self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
        wrong=copy.deepcopy(answer)
        wrong['measurement_assessment']['affected_readings'][0]['observation']['reading_id']='invented'
        self.assertIn('measurement_diagnosis',task.evaluate_episode(lab,wrong)['failed_gates'])
        lab._evidence_receipts.clear()
        self.assertTrue(task.evaluate_episode(lab,dict(answer,measurements=[{'reading_id':'foreign'}]*2))['passed'])
    def test_equivalent_response_program_is_accepted(self):
        from phybench.core.observation_review import private_report
        from tools.evaluation.audit_identification_result_only import public_truth_answer
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual):
                    lab=self.make_lab(level,visual);answer=public_truth_answer(lab)
                    model=copy.deepcopy(answer['response_model'])
                    model['outputs']={key:'('+expr+')+0' for key,expr in model['outputs'].items()}
                    result=task.evaluate_episode(lab,dict(response_model=model,
                           measurement_assessment=private_report(answer['observation_review'])))
                    self.assertTrue(result['passed'],result['reason'])
    def test_invalid_numbers_units_family_and_freeze(self):
        from phybench.robot_free.isolation import dispatch,public_tools
        from tools.evaluation.audit_identification_result_only import truth_answer,public_truth_answer
        lab=self.make_lab('L4');answer=truth_answer(lab)
        for key in KEYS:
            for value in (None,True,'1',float('nan'),float('inf')):
                changed=dict(answer);changed[key]=value;self.assertFalse(task.evaluate_episode(lab,changed)['valid'])
        for changed in (None,{},dict(answer,response_family='unknown')):
            self.assertFalse(task.evaluate_episode(lab,changed)['valid'])
        changed=copy.deepcopy(answer);changed.pop('measurement_assessment');self.assertFalse(task.evaluate_episode(lab,changed)['passed'])
        tools=public_tools(lab);public=public_truth_answer(lab)
        self.assertTrue(dispatch(tools,dict(name='submit',args=[],kwargs=public))['success'])
        with self.assertRaises(ValueError):lab.acquire()
        self.assertFalse(dispatch(tools,dict(name='submit',args=[],kwargs=public))['success'])
    def test_actual_visual_receipts_only_lockin_view(self):
        lab=self.make_lab(visual=True);reply=lab.acquire()
        self.assertTrue(reply['success']);ids=set(lab.events[-1]['reading_ids'])
        self.assertTrue(all('value' not in row for row in reply['observation']['readings']))
        irrelevant={'view':'response_plot','image_path':'plot.png'}
        lab.on_capture_prepared('acquire',{},irrelevant)
        lab.on_model_images_selected('acquire',{},[irrelevant]);lab.on_model_inputs_delivered()
        self.assertFalse(lab._evidence_receipts)
        frame={'view':'dual_displacement','image_path':'dial.png'}
        lab.on_capture_prepared('acquire',{},frame)
        self.assertTrue(lab.acquire()['success'])
        lab.on_model_images_selected('acquire',{},[frame])
        self.assertFalse(lab._evidence_receipts)
        lab.on_model_inputs_delivered()
        self.assertEqual(lab._evidence_receipts,ids)
        self.assertTrue(ids.isdisjoint(lab.events[-1]['reading_ids']))
    def test_locked_basis_cannot_be_obtained_after_lock(self):
        directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
        lab=task.create_visual_lab(seed=7,difficulty='L3',output_dir=Path(directory.name));commit=lab.commit_prediction
        def late(*args):lab._evidence_receipts.clear();return commit(*args)
        with patch.object(lab,'commit_prediction',side_effect=late):answer=task.reference_solve(lab)
        self.assertTrue(task.evaluate_episode(lab,answer)['outcome']['scientific_result_correct'])
    def test_wrong_notebook_prediction_does_not_change_final_science(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.make_lab('L3');answer=truth_answer(lab)
        self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
        # Predictions are optional notebook data and cannot alter the result.
        lab.predictions=[{'values':[0.,0.,0.,0.], 'settings':{'frequency':1.}}]
        self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
        wrong=copy.deepcopy(answer);wrong['k12_n_m']*=10
        self.assertFalse(task.evaluate_episode(lab,wrong)['passed'])
    def test_different_frequency_acquisitions_preserve_scientific_checks(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for frequency in (.3, 1., 3.):
            lab=self.make_lab('L1');self.assertTrue(lab.set_frequency(frequency)['success'])
            self.assertTrue(lab.acquire()['success'])
            answer=truth_answer(lab)
            self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
            wrong=copy.deepcopy(answer);wrong['k1_n_m']*=10
            self.assertFalse(task.evaluate_episode(lab,wrong)['passed'])
    def test_prediction_history_is_optional(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.make_lab('L1');answer=truth_answer(lab)
        for notebook in ([],[{'settings':{'frequency':3.},'values':[0]*4}],None):
            lab.predictions=notebook
            self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
    def test_joint_fit_uses_extra_real_data_and_budget_preserves_booleans(self):
        from phybench.core.execution import MAX_TOOL_REQUESTS
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.make_lab();lab.set_frequency(.61);lab.acquire();answer=truth_answer(lab)
        self.assertTrue(task.evaluate_episode(lab,answer)['passed'])
        lab._execution_tool_requests=MAX_TOOL_REQUESTS+1
        r=task.evaluate_episode(lab,answer)
        self.assertTrue(r['outcome']['scientific_result_correct'])
        self.assertIsNone(r['outcome']['evidence_sufficient']);self.assertFalse(r['passed'])
    def test_tiny_frequency_and_mass_changes_do_not_make_design(self):
        from phybench.tasks.coupled_mode_identification.evidence import design
        lab=self.make_lab()
        for f,d,m in ((.5,0,0),(.5,0,0),(.51,1,.001),(.52,0,.002),(.53,1,.003),(.54,1,.004)):
            lab.set_frequency(f);lab.set_drive(d);lab.set_added_mass(m);lab.acquire()
        lookup={r['reading_id']:r for r in lab._displayed}
        self.assertFalse(design(lab.events,lab.events[0],lookup)[0])
    def test_alternative_frequency_drive_mass_route(self):
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
                lab=(task.create_visual_lab if visual else task.create_lab)(seed=23,difficulty=level,output_dir=Path(directory.name))
                answer=task.reference_solve(lab,alternative=True)
                self.assertTrue(task.evaluate_episode(lab,answer)['passed'],(level,visual))
    def test_l2_and_l4_reports_localize_the_displayed_anomaly(self):
        from phybench.core.measurement_diagnosis import targets
        for level in ('L2','L4'):
            for visual in (False,True):
                directory=tempfile.TemporaryDirectory();self.addCleanup(directory.cleanup)
                lab=(task.create_visual_lab if visual else task.create_lab)(seed=7,difficulty=level,output_dir=Path(directory.name))
                answer=task.reference_solve(lab);expected=targets(lab)
                self.assertTrue(expected)
                self.assertEqual(answer['measurement_assessment']['affected_readings'],expected)
                self.assertTrue(task.evaluate_episode(lab,answer)['passed'])

    def test_prediction_requires_strict_finite_json_numbers(self):
        lab=self.make_lab()
        for value in (True,'0',float('nan'),float('inf')):
            self.assertFalse(lab.commit_prediction(value,0.,0.,0.)['success'])
            self.assertEqual(lab.predictions,[])
