"""Conductivity physics, reliability and scientific-result regressions."""
import copy
import tempfile
import unittest
from pathlib import Path
from phybench.tasks.conductometric_kinetics import robot_free as api
from phybench.tasks.conductometric_kinetics.contract import FIELDS
from phybench.tasks.conductometric_kinetics.evidence import calibration

class ConductometricKineticsTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
    def lab(self,seed=0,level='L1',visual=False):
        return (api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=Path(self.directory.name))
    def reference(self,**kwargs):
        lab=self.lab(**kwargs);api.reference_solve(lab)
        return lab,copy.deepcopy(lab.submitted_answer)
    def outcome(self,lab,answer):return api.evaluate_episode(lab,answer)['outcome']
    def acquire(self,lab,settings=((25,25,25),(15,35,25),(25,25,35)),times=(120,360,720,1200),standards=3):
        for _ in range(standards):lab.measure_standard(1.41)
        for setting in settings:
            lab.prepare(*setting)
            for dt in times:lab.wait(dt)
        return dict(lab.truth(),measurements=lab.reference_readings(),reasoning='Cross-condition fit')
    def test_reference_matrix(self):
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                for seed in range(20):
                    with self.subTest(level=level,visual=visual,seed=seed):
                        lab,answer=self.reference(seed=seed,level=level,visual=visual)
                        result=api.evaluate_episode(lab,answer)
                        self.assertTrue(result['passed'],result['outcome'])
                        self.assertEqual(result['score'],1.);self.assertEqual(result['score_components'],{})
                        self.assertLessEqual(lab._calls,200)
    def test_pairing_and_fixed_local_anomaly(self):
        from phybench.core.sparse_observation import sparse_fault
        for seed in range(20):
            for ideal,disturbed in (('L1','L2'),('L3','L4')):
                a,b=[self.lab(seed=seed,level=d) for d in (ideal,disturbed)]
                self.assertEqual(a.truth(),b.truth());self.assertEqual(a.public_setup(),b.public_setup())
                for lab in (a,b):
                    for _ in range(10):self.assertTrue(lab.measure_standard(1.41)['success'])
                for i,(left,right) in enumerate(zip(a.standards,b.standards)):
                    self.assertAlmostEqual(right['value']-left['value'],.25 if sparse_fault(seed,lab.task_id,i) else 0.)
                before=copy.deepcopy(b._displayed);b.read_instruments();self.assertEqual(before,b._displayed)
    def test_independent_booleans_and_budget(self):
        from phybench.core.execution import MAX_TOOL_REQUESTS
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                lab=self.lab(level=level,visual=visual);answer=truth_answer(lab)
                out=self.outcome(lab,dict(answer,measurements=[],reasoning=False))
                self.assertTrue(out['scientific_result_correct']);self.assertIsNone(out['evidence_sufficient'])
                wrong=copy.deepcopy(answer);wrong['k_ref']*=10
                self.assertFalse(self.outcome(lab,wrong)['scientific_result_correct'])
                lab._execution_tool_requests=MAX_TOOL_REQUESTS+1
                out=self.outcome(lab,answer)
                self.assertTrue(out['scientific_result_correct']);self.assertFalse(out['complete_task_success'])
    def test_calibration_requires_two_later_controls(self):
        self.assertFalse(calibration([1.66,1.41])[1]);self.assertTrue(calibration([1.66,1.41,1.41])[1])
        self.assertFalse(calibration([1.66,1.41,1.44])[1])
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab(level='L2')
        for _ in range(3):self.assertTrue(lab.measure_standard(1.41)['success'])
        answer=truth_answer(lab)
        self.assertTrue(api.evaluate_episode(lab,dict(answer,measurements=[]))['passed'])
        wrong=copy.deepcopy(answer);wrong['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
        self.assertIn('measurement_diagnosis',api.evaluate_episode(lab,wrong)['failed_gates'])
    def test_fabrication_duplicate_cross_episode_omission_and_corruption(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab();lab.measure_standard(1.41);answer=truth_answer(lab)
        other=self.lab();other.measure_standard(1.41)
        for operation in ('duplicate','fabricate','omit','cross_episode','corrupt'):
            with self.subTest(operation=operation):
                row=copy.deepcopy(lab._displayed[0]);report=[row]
                if operation=='duplicate':report.append(copy.deepcopy(row))
                if operation=='fabricate':report[0]['reading_id']='invented'
                if operation=='omit':report=[]
                if operation=='cross_episode':report[0]['reading_id']=other.standards[0]['id']
                if operation=='corrupt':report[0]['value']+=.02
                result=api.evaluate_episode(lab,dict(answer,measurements=report))
                self.assertTrue(result['passed'],(operation,result['reason']))
                self.assertIsNone(result['outcome']['evidence_sufficient'])
    def test_invalid_submissions_and_units(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab();answer=truth_answer(lab)
        for value in (True,'0.12',float('nan'),float('inf'),None):
            for key in FIELDS:
                changed=dict(answer);changed[key]=value
                self.assertFalse(api.evaluate_episode(lab,changed)['valid'])
        for value in (None,{}):
            self.assertFalse(api.evaluate_episode(lab,value)['valid'])
        self.assertTrue(api.evaluate_episode(lab,dict(answer,measurements=[{'unit':'wrong'}],reasoning=''))['passed'])
        missing=copy.deepcopy(answer);missing.pop('measurement_assessment')
        self.assertFalse(api.evaluate_episode(lab,missing)['valid'])
    def test_visual_receipts_and_numeric_isolation(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab(visual=True);result=lab.measure_standard(1.41)
        self.assertNotIn('value',result['observation']['readings'][0]);self.assertEqual(lab._evidence_receipts,set())
        frame=dict(view='conductivity_meter',image_path='m.png')
        lab.on_capture_prepared('measure_standard',{},frame)
        lab.on_model_images_selected('measure_standard',{},[frame])
        self.assertEqual(lab._evidence_receipts,set())
        lab.on_model_inputs_delivered()
        self.assertEqual(lab._evidence_receipts,{lab._displayed[0]['reading_id']})
        answer=truth_answer(lab);lab._evidence_receipts.clear()
        self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
        self.assertIsNone(self.outcome(lab,answer)['evidence_sufficient'])
    def test_short_and_alternative_conditions_do_not_gate_final_science(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for settings,times in (
            (((25,25,25),(24.9,25,25.1),(25,25,25.2)),(120,360,720)),
            (((25,25,25),(15,35,25),(25,25,35)),(1,1,1))):
            lab=self.lab();self.acquire(lab,settings,times);answer=truth_answer(lab)
            self.assertTrue(api.evaluate_episode(lab,dict(answer,measurements=[]))['passed'])
            wrong=copy.deepcopy(answer);wrong['k_ref']*=10
            self.assertFalse(api.evaluate_episode(lab,wrong)['passed'])
    def test_alternative_conditions_and_scientific_tolerance_edges(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L1','L2','L3','L4'):
            lab=self.lab(seed=23,level=level)
            self.acquire(lab,((30,20,21.24),(12,38,21.24),(30,20,38.36)),(180.4,420.2,900.3,1800.1))
            answer=truth_answer(lab)
            self.assertTrue(api.evaluate_episode(lab,answer)['passed'])
            for sign in (-1,1):
                changed=copy.deepcopy(answer)
                for key,tol,relative in zip(FIELDS,(.08,.08,.04),(True,True,False)):
                    changed[key]+=sign*tol*(abs(answer[key]) if relative else 1)
                self.assertTrue(api.evaluate_episode(lab,changed)['passed'])
    def test_optional_hypothesis_and_submission_freeze(self):
        from phybench.robot_free.isolation import dispatch,public_tools
        from tools.evaluation.audit_identification_result_only import public_truth_answer
        lab=self.lab();tools=public_tools(lab);answer=public_truth_answer(lab)
        bad=copy.deepcopy(answer);bad.pop('observation_review')
        self.assertFalse(dispatch(tools,dict(name='submit',args=[],kwargs=bad))['success'])
        self.assertIsNone(lab.submitted_answer)
        self.assertTrue(dispatch(tools,dict(name='submit',args=[],kwargs=answer))['success'])
        self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
        self.assertFalse(dispatch(tools,dict(name='submit',args=[],kwargs=answer))['success'])
    def test_extra_obtained_records_remain_optional(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab();lab.prepare(23,27,29);lab.wait(310);answer=truth_answer(lab)
        for notes in ([],[{'reading_id':'foreign','value':False}],None):
            self.assertTrue(api.evaluate_episode(lab,dict(answer,measurements=notes))['passed'])
        wrong=copy.deepcopy(answer);wrong['k_ref']*=10
        self.assertFalse(api.evaluate_episode(lab,wrong)['passed'])
    def test_usd_build_and_all_views(self):
        from tests.unit.new_experiment_contract import ContractChecks
        checks=ContractChecks();checks.task='conductometric_kinetics';checks.directory=self.directory
        checks.lab=self.lab;checks.module=api
        checks.assertEqual=self.assertEqual;checks.assertTrue=self.assertTrue;checks.skipTest=self.skipTest
        checks.test_usd_build_and_all_cameras()
