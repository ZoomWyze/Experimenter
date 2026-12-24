"""Adversarial identity, delivery, model support and recoverable prediction cases."""
import copy,tempfile,unittest
from pathlib import Path
from phybench.tasks.hysteresis_memory_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.hysteresis_memory_identification.evidence import assess
from phybench.tasks.hysteresis_memory_identification.model import MU0

class HysteresisAuditTests(unittest.TestCase):
    def lab(self,level='L1',visual=False,seed=0):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        return (create_visual_lab if visual else create_lab)(seed=seed,difficulty=level,output_dir=Path(tmp.name))
    def solved(self,level='L1',visual=False,seed=0,open_lab=False):
        lab=self.lab(level,visual,seed)
        if open_lab:
            submit=lab.submit;captured={}
            def collect(**kwargs):captured.update(copy.deepcopy(kwargs));return {'success':True}
            lab.submit=collect;reference_solve(lab);lab.submit=submit;answer=captured
        else:answer=reference_solve(lab)
        return lab,answer
    def test_no_hypothesis_order(self):
        lab=self.lab();lab.state_hypothesis=lambda **kw:{'success':True}
        self.assertTrue(evaluate_episode(lab,reference_solve(lab))['passed'])
    def test_correct_science_without_notes(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hysteresis_memory_identification", "report")
    def test_foreign_reports_are_optional(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hysteresis_memory_identification", "report")
    def test_page_delivery_selection_and_delay(self):
        lab=self.lab(visual=True);lab.ramp_field(1800,.2);first=lab.events[-1]
        image={'view':'flux_meter','image_path':'page.png'}
        lab.on_capture_prepared('observe',{},image)
        lab.set_display_page(1);lab.ramp_field(-1800,1)
        self.assertFalse(lab._evidence_receipts)
        lab.on_model_images_selected('observe',{},[image]);self.assertFalse(lab._evidence_receipts)
        lab.on_model_inputs_delivered();self.assertEqual(lab._evidence_receipts,set(first['reading_ids'][:36]))
        for page,count in ((1,36),(2,2)):
            lab._evidence_receipts.clear();lab.set_display_page(page)
            lab.on_capture_prepared('observe',{},image);lab.on_model_images_selected('observe',{},[image]);lab.on_model_inputs_delivered()
            self.assertEqual(len(lab._evidence_receipts),count)
    def test_scope_overview_and_unselected_do_not_count(self):
        lab=self.lab(visual=True);lab.ramp_field(1800,1)
        for view in ('hysteresis_scope','overview','instruments'):
            image={'view':view,'image_path':view+'.png'}
            lab.on_capture_prepared('observe',{},image);lab.on_model_images_selected('observe',{},[image]);lab.on_model_inputs_delivered()
        image={'view':'flux_meter','image_path':'page.png'}
        lab.on_capture_prepared('observe',{},image);lab.on_model_images_selected('observe',{},[]);lab.on_model_inputs_delivered()
        self.assertFalse(lab._evidence_receipts)
    def test_reference_uses_own_field_and_preserves_sample(self):
        lab=self.lab('L3');lab.ramp_field(700,.3);before=lab.truth();state=copy.deepcopy(lab.path);h=lab._model.h;p=lab._model.polarization
        lab.connect_reference();lab.ramp_field(1200,1);r=lab.hold_field(2)['observation']['readings']
        self.assertTrue(all(x['value']==1200 for x in r[::2]));self.assertEqual(lab.path,state)
        lab.connect_sample();self.assertEqual(lab._model.h,h);self.assertEqual(lab._model.polarization,p);self.assertEqual(lab.truth(),before)
    def test_required_review_validity(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hysteresis_memory_identification", "review")
    def test_scientific_counterexamples_fail(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hysteresis_memory_identification", "science")
    def test_wrong_pairing_rejected_by_received_data_without_truth(self):
        from tests.unit.current_contract_fixtures import unsubmitted_reference
        from phybench.tasks.hysteresis_memory_identification import robot_free as api
        lab=self.lab();a=unsubmitted_reference(lab,api);a['down_fields']=a['down_fields'][::-1]
        lab.truth=lambda:(_ for _ in ()).throw(AssertionError('truth is not evidence'))
        checks,_=assess(lab,a);self.assertFalse(next(x for x in checks if x['id']=='reported_model_supported')['passed'])
    def test_prediction_history_is_optional(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hysteresis_memory_identification", "prediction")
    def test_invalid_fields_and_freeze(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "hysteresis_memory_identification", "validity")
    def test_budget_does_not_rewrite_independent_booleans(self):
        lab,a=self.solved();lab._transcript.extend([{'type':'tool_call'}]*201);r=evaluate_episode(lab,a)
        self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient']);self.assertFalse(r['passed'])
    def test_submission_freezes_operations(self):
        lab,a=self.solved()
        with self.assertRaises(ValueError):lab.hold_field(1)
    def test_empty_oracle_does_not_claim_readout(self):
        lab=self.lab(visual=True);self.assertEqual(lab.reference_readings(),[])
        self.assertFalse(getattr(lab,'_display_oracle',False))
    def test_three_public_setups_and_schemas_are_equal(self):
        from phybench.studio.catalog import TASKS
        from tools.evaluation.run_numerical_model import numeric_task
        labs=[self.lab(x) for x in ('L1','L2','L3','L4')]
        self.assertTrue(all(l.public_setup()==labs[0].public_setup() for l in labs))
        visual=TASKS[labs[0].task_id];numeric=numeric_task(labs[0].task_id,labs[0])
        self.assertEqual(visual.task_prompt,numeric.task_prompt)
        self.assertEqual(next(t for t in visual.tools if t['name']=='submit'),next(t for t in numeric.tools if t['name']=='submit'))

if __name__=='__main__':unittest.main()
