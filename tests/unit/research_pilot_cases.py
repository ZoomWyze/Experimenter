"""Cross-entrypoint regressions for the three new research pilots."""
import copy
import importlib
import json
import tempfile
import unittest
from phybench.studio.catalog import TASKS
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.core.public_precision import require_private_precision


class PilotContractCases:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.module = importlib.import_module('phybench.tasks.'+self.task_id+'.robot_free')

    def lab(self, visual=False, level='L1', seed=0):
        factory = self.module.create_visual_lab if visual else self.module.create_lab
        return factory(seed=seed, output_dir=self.tmp.name, difficulty=level)

    def test_missing_and_malformed_review_do_not_freeze(self):
        lab=self.lab();self.module.reference_solve(lab)
        answer=copy.deepcopy(lab.submitted_answer);lab._submitted_answer=None
        answer.pop('measurement_assessment')
        self.assertFalse(lab.submit(**answer)['success'])
        self.assertIsNone(lab.submitted_answer)
        answer['measurement_assessment']={'anomaly_detected':'false','affected_readings':[]}
        self.assertFalse(lab.submit(**answer)['success'])
        self.assertIsNone(lab.submitted_answer)
        answer['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
        self.assertTrue(lab.submit(**answer)['success'])

    def test_incorrect_review_is_a_scientific_failure(self):
        lab=self.lab(level='L4');self.module.reference_solve(lab)
        answer=copy.deepcopy(lab.submitted_answer)
        answer['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
        result=self.module.evaluate_episode(lab,answer)
        self.assertTrue(result['valid']);self.assertFalse(result['passed'])
        self.assertIn('measurement_diagnosis',result['failed_gates'])

    def test_no_ordinary_records_or_hypotheses_are_required(self):
        lab=self.lab();self.module.reference_solve(lab)
        answer=copy.deepcopy(lab.submitted_answer)
        answer.pop('measurements',None);answer.pop('reasoning',None)
        lab._hypotheses=[]
        self.assertTrue(self.module.evaluate_episode(lab,answer)['passed'])

    def test_final_public_contract_has_private_precision_and_hook(self):
        lab=self.lab()
        require_private_precision(TASKS[self.task_id].task_prompt)
        require_private_precision(TASKS[self.task_id].tools)
        tools=public_tools(lab)
        require_private_precision(lab.help())
        self.assertNotIn('private_measurement_targets',tools)
        for injected in ('maximum prediction error < 0.02','absolute scalar response error <= 0.01','verification uses 77 queries'):
            with self.assertRaises(ValueError):require_private_precision(injected)

    def test_visual_receipts_hide_values_and_replay_is_immutable(self):
        lab=self.lab(visual=True,level='L4')
        for _ in range(6):
            reply=self.acquire(lab)
            self.assertTrue(reply['success'])
            self.assertTrue(reply['observation']['readings'])
            self.assertTrue(all('value' not in r for r in reply['observation']['readings']))
        before=copy.deepcopy(lab.scene_state())
        lab.observe(view='meter');lab.read_instruments()
        self.assertEqual(before,lab.scene_state())
        self.assertEqual(len(lab.private_measurement_targets()),1)

    def test_scientific_pairs_and_public_setup_are_equal(self):
        for a,b in [('L1','L2'),('L3','L4')]:
            one,two=self.lab(level=a),self.lab(level=b)
            self.assertEqual(one.truth(),two.truth())
            self.assertEqual(one.public_setup(),two.public_setup())

    def test_wrong_scientific_result_fails(self):
        lab=self.lab();self.module.reference_solve(lab)
        answer=copy.deepcopy(lab.submitted_answer)
        self.corrupt(lab,answer)
        self.assertFalse(self.module.evaluate_episode(lab,answer)['passed'])

    def test_correct_fixture_without_any_acquisition_can_pass(self):
        # Developer truth fixtures prove there is no hidden process gate.
        for visual in (False,True):
            lab=self.lab(visual=visual,level='L4')
            answer=self.unobserved_fixture(lab)
            answer['observation_review']={'status':'consistent','readings':[]}
            reply=dispatch(public_tools(lab),dict(name='submit',args=[],kwargs=answer))
            self.assertTrue(reply['success'],reply)
            self.assertEqual(lab.events,[])
            self.assertTrue(self.module.evaluate_episode(lab,lab.submitted_answer)['passed'])

    def test_wrong_optional_notebook_cannot_override_scientific_result(self):
        lab=self.lab();self.module.reference_solve(lab)
        answer=copy.deepcopy(lab.submitted_answer)
        answer['measurements']=[{'reading_id':'invented','value':-999,'unit':'wrong'}]
        answer['reasoning']='An intentionally incorrect optional notebook.'
        self.assertTrue(self.module.evaluate_episode(lab,answer)['passed'])

    def test_request_budget_boundary_and_public_freeze(self):
        for total_before,accepted in ((199,True),(200,False)):
            lab=self.lab();answer=self.unobserved_fixture(lab)
            answer['observation_review']={'status':'consistent','readings':[]}
            tools=public_tools(lab)
            while lab._calls<total_before:
                self.assertTrue(lab.help()['success'])
            reply=dispatch(tools,dict(name='submit',args=[],kwargs=answer))
            self.assertEqual(reply['success'],accepted)
            if accepted:
                self.assertTrue(self.module.evaluate_episode(lab,lab.submitted_answer)['passed'])
                self.assertFalse(dispatch(tools,dict(name='help',args=[],kwargs={}))['success'])
            else:
                self.assertIsNone(lab.submitted_answer)

    def test_scene_plan_preserves_public_broker_identity(self):
        from tools.tasks.scene_check import plan
        commands=plan(self.task_id,seed=0,difficulty='L4',run_name='pilot-plan',
                      capture_root='/workspace/runs',max_captures=100,
                      extra_views=('overview','apparatus','instruments','meter','plot'))
        submitted=[c for c in commands if c.get('name')=='submit']
        self.assertEqual(len(submitted),1)
        self.assertTrue(submitted[0]['result']['success'])
        self.assertEqual({c['arguments']['view'] for c in commands[-5:]},set(self.lab().views))

