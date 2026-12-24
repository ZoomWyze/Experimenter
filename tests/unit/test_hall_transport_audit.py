"""Hall outcome, independent fit, immutable identity and image delivery checks."""
import copy,json,tempfile,unittest
from pathlib import Path
import numpy as np
from phybench.tasks.hall_transport_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.hall_transport_identification.physics import voltage
from phybench.robot_free.evidence_receipts import received


class HallAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.fixtures={}
        for level in ('L1','L2','L3'):
            lab=create_lab(seed=7,difficulty=level,output_dir=Path(cls.tmp.name)/level)
            reference_solve(lab);cls.fixtures[level]=lab
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def fixture(self,level='L1'):
        lab=copy.deepcopy(self.fixtures[level]);return lab,lab.submitted_answer
    def test_optional_records_do_not_gate_science(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hall_transport_identification", "report")
    def test_no_hypothesis_order_or_weighted_score(self):
        lab,answer=self.fixture('L3');lab._hypotheses=[];r=evaluate_episode(lab,answer)
        self.assertTrue(r['passed']);self.assertEqual(r['score_weights'],{});self.assertEqual(r['score_components'],{})
    def test_invalid_scientific_fields_and_freeze(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hall_transport_identification", "validity")
    def test_unsupported_parameters_fail_evidence_without_truth_access(self):
        from phybench.tasks.hall_transport_identification.evidence import assess
        from tests.unit.current_contract_fixtures import unsubmitted_reference
        from phybench.tasks.hall_transport_identification import robot_free as api
        lab=create_lab(seed=7,difficulty='L1',output_dir=self.tmp.name)
        answer=unsubmitted_reference(lab,api);answer['mobility_fast']*=2
        lab.truth=lambda: (_ for _ in ()).throw(AssertionError('hidden truth access'))
        checks,_=assess(lab,answer)
        self.assertFalse(next(c['passed'] for c in checks if c['id']=='reported_parameters_supported'))
    def test_prediction_history_does_not_gate(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hall_transport_identification", "prediction")
    def test_required_review_is_checked(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hall_transport_identification", "review")
    def test_l1_l2_parameters_and_normal_displays_pair(self):
        from phybench.core.sparse_observation import sparse_fault
        for seed in range(20):
            for clean,disturbed in (('L1','L2'),('L3','L4')):
                a=create_lab(seed=seed,difficulty=clean,output_dir=self.tmp.name);b=create_lab(seed=seed,difficulty=disturbed,output_dir=self.tmp.name)
                self.assertEqual(a.truth(),b.truth());self.assertEqual(a.public_setup(),b.public_setup())
                for _ in range(3):a.acquire();b.acquire()
                for index in range(3):
                    x=a._displayed[index*4:index*4+4];y=b._displayed[index*4:index*4+4]
                    changed=sum(left['value']!=right['value'] for left,right in zip(x,y))
                    self.assertEqual(bool(changed),sparse_fault(seed,b.task_id,index))
                original=b.reference_readings();b.read_instruments();self.assertEqual(original,b.reference_readings())
    def test_tensor_parity_and_current_reversal(self):
        lab,_=self.fixture('L3');p=lab.truth()
        for b in (.1,.5,1.9):
            x,y=voltage(b,.8,**p);xx,yy=voltage(-b,.8,**p);xi,yi=voltage(b,-.8,**p)
            self.assertAlmostEqual(float(x),float(xx),places=10)
            self.assertAlmostEqual(float(y+yy),float(2*(p['contact_mix']*x+p['offset_mv'])),places=10)
            self.assertAlmostEqual(float(xi),float(-x),places=10);self.assertAlmostEqual(float(yi+y),2*p['offset_mv'],places=10)
    def test_visual_capture_selection_delivery_and_event_binding(self):
        lab=create_visual_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);lab.acquire()
        capture=dict(camera='instruments',image_path=str(Path(self.tmp.name)/'first.png'))
        ids=set(lab.events[0]['reading_ids']);lab.on_capture_prepared('acquire',{},capture)
        self.assertFalse(any(received(lab,i) for i in ids));lab.acquire()
        lab.on_model_images_selected('acquire',{},[capture]);self.assertFalse(any(received(lab,i) for i in ids))
        lab.on_model_inputs_delivered();self.assertTrue(all(received(lab,i) for i in ids))
        self.assertFalse(any(received(lab,i) for i in lab.events[-1]['reading_ids']))
    def test_plot_overview_and_unselected_capture_cannot_supply_exact_rows(self):
        for view,selected in [('overview',True),('transport_plot',True),('instruments',False)]:
            lab=create_visual_lab(seed=7,difficulty='L1',output_dir=self.tmp.name);lab.acquire()
            capture=dict(camera=view,image_path=str(Path(self.tmp.name)/(view+'.png')))
            lab.on_capture_prepared('acquire',{},capture);lab.on_model_images_selected('acquire',{},[capture] if selected else [])
            lab.on_model_inputs_delivered();self.assertFalse(lab._evidence_receipts)
    def test_visual_reference_is_explicit_oracle_and_receipts_are_optional(self):
        lab=create_visual_lab(seed=7,difficulty='L3',output_dir=self.tmp.name);answer=reference_solve(lab)
        self.assertTrue(evaluate_episode(lab,answer)['passed']);self.assertTrue(lab._display_oracle)
        lab._evidence_receipts=set();r=evaluate_episode(lab,answer)
        self.assertTrue(r['passed']);self.assertIsNone(r['outcome']['evidence_sufficient'])
    def test_budget_only_prevents_complete_success_and_submit_freezes(self):
        lab,answer=self.fixture();lab._transcript.extend(dict(type='tool_call',name='help',sequence=1000+i,arguments={}) for i in range(201))
        r=evaluate_episode(lab,answer)
        self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient']);self.assertFalse(r['passed'])
        with self.assertRaises(ValueError):lab.acquire()
    def test_public_contract_and_submit_schemas_match_both_tracks(self):
        from phybench.studio.catalog import TASKS
        from tools.evaluation.run_numerical_model import numeric_task
        from phybench.core.observation_review import schema as review_schema
        from phybench.core.public_precision import require_private_precision
        lab=create_lab(seed=7,difficulty='L1',output_dir=self.tmp.name)
        visual=TASKS[lab.task_id];numeric=numeric_task(lab.task_id,lab)
        self.assertEqual(numeric.task_prompt,visual.task_prompt)
        submit=lambda t:next(x for x in t.tools if x['name']=='submit')
        self.assertEqual(submit(numeric)['parameters'],submit(visual)['parameters'])
        self.assertEqual(submit(numeric)['parameters']['properties']['observation_review'],review_schema(lab.task_id))
        require_private_precision({'prompt':numeric.task_prompt,'tools':numeric.tools})

    def test_wrong_scientific_parameters_fail(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hall_transport_identification", "science")


if __name__=='__main__':unittest.main()
