"""Scientific-result, physical-model and delivered-display regressions."""
import copy,math,tempfile,unittest
from pathlib import Path
import numpy as np
from phybench.studio.catalog import TASKS
from phybench.tasks.competitive_adsorption_identification import robot_free as module
from phybench.tasks.competitive_adsorption_identification.model import advance,equilibrium,transport_rhs,_transport_rhs

class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.directory.cleanup)
    def lab(self,seed=3,level='L1',visual=False):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        return (module.create_visual_lab if visual else module.create_lab)(seed=seed,output_dir=Path(d.name),difficulty=level)
    def result(self,lab,answer=None):return module.evaluate_episode(lab,lab.submitted_answer if answer is None else answer)
    def acquire(self,lab):
        lab.replace_cartridge();lab.set_feed(.6,0.);lab.set_flow(.04);return lab.acquire(6.)
    def test_reference_all_levels_without_hypothesis_order(self):
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual):
                    lab=self.lab(level=level,visual=visual);module.reference_solve(lab)
                    r=self.result(lab);self.assertTrue(r['passed'],(level,visual,r['reason']))
                    self.assertEqual(r['score_weights'],{});self.assertEqual(r['score'],1.)
                    self.assertIsNone(r['outcome']['evidence_sufficient'])
                    self.assertFalse(any(x.get('name')=='state_hypothesis' for x in lab.transcript))
    def test_final_science_review_and_optional_notes_are_independent(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual):
                    lab=self.lab(level=level,visual=visual)
                    for _ in range(3):self.acquire(lab)
                    answer=truth_answer(lab)
                    good=self.result(lab,answer)
                    self.assertTrue(good['passed'],good['reason'])
                    for notes in ([],None,{'incorrect':'optional'}):
                        result=self.result(lab,dict(answer,measurements=notes,reasoning=False))
                        self.assertTrue(result['passed'],result['reason'])
                        self.assertIsNone(result['outcome']['evidence_sufficient'])
                    wrong=copy.deepcopy(answer);wrong['parameters'][0]*=10
                    self.assertFalse(self.result(lab,wrong)['outcome']['scientific_result_correct'])
                    if level in ('L2','L4'):
                        wrong=copy.deepcopy(answer)
                        wrong['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
                        result=self.result(lab,wrong)
                        self.assertTrue(result['valid'])
                        self.assertIn('measurement_diagnosis',result['failed_gates'])
    def test_l1_l2_physical_pairing_and_fixed_anomaly(self):
        from phybench.core.sparse_observation import sparse_fault
        for seed in range(10):
            a=self.lab(seed,'L1');b=self.lab(seed,'L2');np.testing.assert_array_equal(a._model.parameters,b._model.parameters)
            for _ in range(2):self.acquire(a);self.acquire(b);np.testing.assert_array_equal(a.state,b.state)
            expected=np.zeros(20)
            for event in range(2):
                if sparse_fault(seed, 'competitive_adsorption_identification', event):expected[event*10+4]=.08
            np.testing.assert_allclose(np.array([x['value'] for x in b._displayed])-np.array([x['value'] for x in a._displayed]),expected,atol=1e-12)
            old=copy.deepcopy(b._displayed);b.read_instruments();self.assertEqual(old,b._displayed)
    def test_selected_image_receipt_is_deferred_and_has_five_rows(self):
        from phybench.robot_free.isolation import dispatch,public_tools
        lab=self.lab(visual=True);result=self.acquire(lab);ids=list(lab.events[0]['ids'])
        self.assertTrue(all('value' not in r for r in result['observation']['readings']))
        observation={'frames':[{'view':'effluent_a','image_path':'C:/audit/a.png'},{'view':'effluent_b','image_path':'C:/audit/b.png'}]}
        lab.on_capture_prepared('acquire',{'duration':6.},observation)
        lab.on_model_images_selected('acquire',{'duration':6.},[observation['frames'][0]])
        self.assertEqual(lab.obtained_ids(),set());self.acquire(lab);lab.on_model_inputs_delivered()
        self.assertEqual(lab.obtained_ids(),set(ids[::2]))
        self.assertFalse(dispatch(public_tools(lab),dict(name='commit_prediction',args=[],kwargs={}))['success'])
    def test_overview_failed_capture_and_absent_receipts(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab(visual=True);self.acquire(lab)
        lab.on_capture_succeeded('observe',{},dict(view='overview',image_path='C:/audit/overview.png'))
        lab.on_capture_succeeded('observe',{},dict(view='effluent_a'));self.assertEqual(lab.obtained_ids(),set())
        answer=truth_answer(lab);self.assertTrue(self.result(lab,answer)['passed']);lab._evidence_receipts.clear()
        r=self.result(lab,answer);self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient'])
        for row in lab.transcript:
            if row.get('type')=='tool_result':
                for reading in row.get('observation',{}).get('readings',[]):self.assertNotIn('value',reading)
    def test_report_identity_is_optional_but_review_localization_is_required(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab(level='L2')
        for _ in range(3):self.acquire(lab)
        answer=truth_answer(lab)
        other=self.lab();self.acquire(other)
        self.assertNotEqual(other._displayed[0]['reading_id'],lab._displayed[0]['reading_id'])
        for report in ([],[{'reading_id':other._displayed[0]['reading_id'],'value':'incorrect'}]*2):
            self.assertTrue(self.result(lab,dict(answer,measurements=report))['passed'])
        wrong=copy.deepcopy(answer)
        wrong['measurement_assessment']['affected_readings'][0]['observation']['reading_id']=other._displayed[0]['reading_id']
        self.assertFalse(self.result(lab,wrong)['passed'])
    def test_reference_review_uses_public_history_without_hidden_fault_access(self):
        from phybench.core.measurement_diagnosis import correct
        from phybench.core.observation_review import private_report
        from phybench.robot_free.reference_review import observation_review
        from phybench.tasks.competitive_adsorption_identification.model import PARAMETERS
        class DisplayOnly:
            def __init__(self,lab):
                self.task_id=lab.task_id
                self.events=copy.deepcopy(lab.events)
                self._displayed=copy.deepcopy(lab._displayed)
            def __getattr__(self,name):
                if name in ('truth','_model','seed','difficulty'):
                    raise AssertionError('review attempted hidden access')
                raise AttributeError(name)
        for level in ('L1','L2','L3','L4'):
            with self.subTest(level=level):
                lab=self.lab(level=level)
                for index in range(9):
                    self.assertTrue(lab.replace_cartridge()['success'])
                    self.assertTrue(lab.set_feed(.3+.05*index,.2)['success'])
                    self.assertTrue(lab.set_flow(.04)['success'])
                    self.assertTrue(lab.acquire(6.)['success'])
                truth=lab.truth();parameters=[truth[key] for key in PARAMETERS]
                review=observation_review(DisplayOnly(lab),{'parameters':parameters})
                self.assertTrue(correct(lab,{'measurement_assessment':private_report(review)}))
                self.assertEqual(review['status'],'questioned' if level in ('L2','L4') else 'consistent')
    def test_anomalous_display_is_stable_and_reviewed_after_independent_repeats(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab(level='L2')
        for _ in range(3):self.acquire(lab)
        before=copy.deepcopy(lab._displayed);lab.read_instruments()
        self.assertEqual(lab._displayed,before)
        answer=truth_answer(lab)
        self.assertTrue(answer['measurement_assessment']['anomaly_detected'])
        self.assertTrue(self.result(lab,answer)['passed'])
        answer['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
        self.assertIn('measurement_diagnosis',self.result(lab,answer)['failed_gates'])
    def test_optional_history_does_not_control_correct_science(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab(level='L3');answer=truth_answer(lab)
        self.assertTrue(self.result(lab,answer)['passed'])
        lab.events=[];lab._hypotheses=[];lab.lock=None
        self.assertTrue(self.result(lab,dict(answer,measurements={'foreign':'optional'}))['passed'])
        wrong=copy.deepcopy(answer);wrong['parameters'][0]*=10
        self.assertFalse(self.result(lab,wrong)['passed'])
    def test_replacing_cartridge_resets_physical_state_without_erasing_history(self):
        lab=self.lab();self.assertTrue(self.acquire(lab)['success'])
        first=copy.deepcopy(lab.events)
        self.assertGreater(float(np.linalg.norm(lab.state)),0.)
        self.assertTrue(lab.replace_cartridge()['success'])
        np.testing.assert_array_equal(lab.state,np.zeros_like(lab.state))
        self.assertEqual(lab.elapsed,0.)
        self.assertEqual(lab.events,first)
    def test_invalid_review_can_be_corrected_before_first_accepted_submission(self):
        from phybench.robot_free.isolation import dispatch,public_tools
        from tools.evaluation.audit_identification_result_only import public_truth_answer
        lab=self.lab();tools=public_tools(lab);answer=public_truth_answer(lab)
        bad=copy.deepcopy(answer);bad.pop('observation_review')
        self.assertFalse(dispatch(tools,dict(name='submit',args=[],kwargs=bad))['success'])
        self.assertIsNone(lab.submitted_answer)
        self.assertTrue(dispatch(tools,dict(name='submit',args=[],kwargs=answer))['success'])
        self.assertTrue(self.result(lab)['passed'])
        self.assertFalse(dispatch(tools,dict(name='submit',args=[],kwargs=answer))['success'])
    def test_zero_response_cannot_replace_independent_physical_relationship(self):
        from phybench.core.observation_review import private_report
        from tools.evaluation.audit_identification_result_only import public_truth_answer
        lab=self.lab(level='L3');answer=public_truth_answer(lab)
        model=copy.deepcopy(answer['response_model'])
        model['outputs']={key:'0' for key in model['outputs']}
        result=self.result(lab,dict(response_model=model,
                         measurement_assessment=private_report(answer['observation_review'])))
        self.assertTrue(result['valid'])
        self.assertFalse(result['outcome']['scientific_result_correct'])
        self.assertFalse(result['passed'])
    def test_alternative_pure_b_concentrations(self):
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual):
                    lab=self.lab(level=level,visual=visual);module.reference_solve(lab,alternative=True)
                    result=self.result(lab)
                    self.assertTrue(result['passed'],(level,visual,result['reason']))
    def test_equivalent_quantitative_response_is_accepted(self):
        from phybench.core.observation_review import private_report
        from tools.evaluation.audit_identification_result_only import public_truth_answer
        lab=self.lab(level='L3');answer=public_truth_answer(lab)
        model=copy.deepcopy(answer['response_model'])
        model['outputs']={key:'('+expr+')+0' for key,expr in model['outputs'].items()}
        result=self.result(lab,dict(response_model=model,
                         measurement_assessment=private_report(answer['observation_review'])))
        self.assertTrue(result['passed'],result['reason'])
    def test_invalid_response_model_does_not_freeze_submission(self):
        from phybench.robot_free.isolation import dispatch,public_tools
        from tools.evaluation.audit_identification_result_only import public_truth_answer
        lab=self.lab();tools=public_tools(lab);answer=public_truth_answer(lab)
        bad=copy.deepcopy(answer);bad['response_model']['outputs'].pop(next(iter(bad['response_model']['outputs'])))
        self.assertFalse(dispatch(tools,dict(name='submit',args=[],kwargs=bad))['success'])
        self.assertIsNone(lab.submitted_answer)
        self.assertTrue(dispatch(tools,dict(name='submit',args=[],kwargs=answer))['success'])
        self.assertTrue(self.result(lab)['passed'])
        self.assertFalse(dispatch(tools,dict(name='submit',args=[],kwargs=answer))['success'])
    def test_budget_preserves_scientific_judgment(self):
        from phybench.core.execution import MAX_TOOL_REQUESTS
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab();answer=truth_answer(lab);lab._execution_tool_requests=MAX_TOOL_REQUESTS+1
        r=self.result(lab,answer)
        self.assertTrue(r['outcome']['scientific_result_correct'])
        self.assertIsNone(r['outcome']['evidence_sufficient'])
        self.assertFalse(r['passed'])
    def test_public_setup_and_prompt_layers(self):
        from phybench.core.observation_review import schema as review_schema
        from phybench.core.public_precision import require_private_precision
        s=[self.lab(level=l).public_setup() for l in ('L1','L2','L3','L4')]
        self.assertTrue(all(row==s[0] for row in s))
        task=TASKS[module.ExperimentLab.task_id]
        submit=next(tool for tool in task.tools if tool['name']=='submit')
        self.assertEqual(submit['parameters']['properties']['observation_review'],review_schema(task.task_id))
        require_private_precision({'prompt':task.task_prompt,'tools':task.tools,'help':s[0]})
    def test_conservation_and_segmentation(self):
        p=[.8,2.2,5.5,.8,.35,.05];c=np.tile([.4,.6],(3,1));q=equilibrium(p,c);state=np.array([c,q,q])
        _,_,end=advance(p,state,.4,.6,.04,10.);np.testing.assert_allclose(end,state,atol=2e-8)
        z=np.zeros((3,3,2));_,_,whole=advance(p,z,.6,.6,.04,12.);_,_,mid=advance(p,z,.6,.6,.04,5.);_,_,split=advance(p,mid,.6,.6,.04,7.)
        np.testing.assert_allclose(whole,split,atol=2e-7);self.assertGreaterEqual(float(whole.min()),-1e-8)
    def test_capacity_and_accelerated_equation_equivalence(self):
        p=np.array([.8,2.2,5.5,.8,.35,.05]);rng=np.random.default_rng(35)
        self.assertLess(float(equilibrium(p,[1.,1.]).sum()),.8);self.assertLess(equilibrium(p,[1.,1.])[0],equilibrium(p,[1.,0.])[0])
        for _ in range(20):
            y=rng.uniform(0,1,(3,3,2));c,fast,slow=y;target=equilibrium(p,c);df=p[3]*(target-fast);ds=p[5]*(target-slow)
            old=np.array([4*(np.vstack(([.4,.6],c[:-1]))-c)-5*((1-p[4])*df+p[4]*ds),df,ds]).ravel()
            np.testing.assert_allclose(transport_rhs(y.ravel(),p,.4,.6,.04),old,atol=2e-15)
            np.testing.assert_allclose(_transport_rhs(y.ravel(),p,.4,.6,.04),old,atol=2e-15)

if __name__=='__main__':unittest.main()
