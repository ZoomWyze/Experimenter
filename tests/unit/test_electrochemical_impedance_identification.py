"""Impedance physics, scientific results and visual delivery regressions."""
import copy,tempfile,unittest
from pathlib import Path
import numpy as np
from phybench.tasks.electrochemical_impedance_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from phybench.tasks.electrochemical_impedance_identification.model import impedance
from phybench.tasks.electrochemical_impedance_identification.inverse import fit,response
from phybench.tasks.electrochemical_impedance_identification.evidence import design

class ImpedanceOutcomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup);cls.solved={}
        for level in ('L1','L2','L3'):
            lab=create_lab(seed=0,difficulty=level,output_dir=Path(cls.tmp.name));reference_solve(lab);cls.solved[level]=lab
    def lab(self,level='L1',visual=False,seed=7):return (create_visual_lab if visual else create_lab)(seed=seed,difficulty=level,output_dir=Path(self.tmp.name))
    def test_optional_notebook_and_measurements_do_not_gate(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "electrochemical_impedance_identification", "report")
    def test_wrong_scientific_parameters_fail(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "electrochemical_impedance_identification", "science")
    def test_invalid_scientific_fields_and_submission_freeze(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "electrochemical_impedance_identification", "validity")
    def test_paired_physics_and_immutable_local_anomaly(self):
        from phybench.core.sparse_observation import sparse_fault
        for ideal,disturbed in (('L1','L2'),('L3','L4')):
            a,b=[self.lab(l,seed=21) for l in (ideal,disturbed)]
            self.assertEqual(a.truth(),b.truth());self.assertEqual(a.public_setup(),b.public_setup())
            for lab in (a,b):
                lab.load_cell();lab.set_frequency(.01)
                for _ in range(3):self.assertTrue(lab.acquire()['success'])
            for i in range(3):
                rows_a=[r for r in a._displayed if r['reading_id'] in a.events[i]['reading_ids']]
                rows_b=[r for r in b._displayed if r['reading_id'] in b.events[i]['reading_ids']]
                delta=[right['value']-left['value'] for left,right in zip(rows_a,rows_b)]
                self.assertEqual(sum(abs(v)>1 for v in delta),int(sparse_fault(21,b.task_id,i)))
            old=copy.deepcopy(b._displayed);b.read_instruments();self.assertEqual(old,b._displayed)
    def test_acquired_fault_requires_correct_localization(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L2','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual):
                    lab=self.lab(level,visual);lab.load_cell()
                    for _ in range(3):self.assertTrue(lab.acquire()['success'])
                    answer=truth_answer(lab)
                    self.assertTrue(answer['measurement_assessment']['anomaly_detected'])
                    self.assertTrue(evaluate_episode(lab,answer)['passed'])
                    wrong=copy.deepcopy(answer)
                    wrong['measurement_assessment']['affected_readings'][0]['observation']['reading_id']='foreign'
                    result=evaluate_episode(lab,wrong)
                    self.assertTrue(result['valid'])
                    self.assertIn('measurement_diagnosis',result['failed_gates'])
    def test_calibration_must_explain_certified_resistor(self):
        lab=self.lab();lab.connect_standard();lab.acquire();lab._displayed[1]['value']=110.
        rows={r['reading_id']:r for r in lab._displayed};self.assertFalse(design(lab.events,rows)['calibrated'])
    def test_same_frequency_linearity_requires_amplitude_separation(self):
        lab=self.solved['L1'];rows={r['reading_id']:r for r in lab._displayed};events=copy.deepcopy(lab.events)
        self.assertTrue(design(events,rows)['linear'])
        for e in events:e['amplitude']=5.
        self.assertFalse(design(events,rows)['linear'])
    def test_visual_receipts_require_actual_meter_delivery(self):
        from tools.evaluation.audit_identification_result_only import truth_answer
        lab=self.lab('L2',True);lab.load_cell();lab.acquire();answer=truth_answer(lab)
        self.assertTrue(evaluate_episode(lab,answer)['passed'])
        bad=copy.deepcopy(answer);bad['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]}
        if answer['measurement_assessment']['anomaly_detected']:
            self.assertIn('measurement_diagnosis',evaluate_episode(lab,bad)['failed_gates'])
        lab._evidence_receipts.clear()
        self.assertTrue(evaluate_episode(lab,answer)['passed'])
        self.assertIsNone(evaluate_episode(lab,answer)['outcome']['evidence_sufficient'])
    def test_capture_identity_bound_before_later_acquisition_and_selection(self):
        lab=self.lab(visual=True);lab.load_cell();lab.acquire();ids=lab.events[-1]['reading_ids']
        lab.on_capture_prepared('acquire',{},dict(view='impedance_meter',image_path='first.png'))
        lab.acquire();lab.on_model_images_selected('acquire',{},[dict(image_path='first.png')]);self.assertFalse(lab._evidence_receipts)
        lab.on_model_inputs_delivered();self.assertEqual(lab._evidence_receipts,set(ids))
        lab.on_capture_prepared('observe',dict(view='nyquist_plot'),dict(view='nyquist_plot',image_path='plot.png'))
        lab.on_model_images_selected('observe',dict(view='nyquist_plot'),[dict(image_path='plot.png')]);lab.on_model_inputs_delivered();self.assertEqual(lab._evidence_receipts,set(ids))
    def test_visual_replies_do_not_expose_raw_values(self):
        lab=self.lab(visual=True);lab.load_cell();r=lab.acquire();self.assertTrue(r['success']);self.assertTrue(all('value' not in row for row in r['observation']['readings']))
        self.assertFalse(lab.read_instruments()['success']);before=lab.scene_state();lab.observe('impedance_meter');self.assertEqual(lab.scene_state(),before)
    def test_prediction_history_is_optional(self):
        from tests.unit.identification_contract_cases import contract_case
        contract_case(self, "electrochemical_impedance_identification", "prediction")
    def test_pending_lock_freshness_and_numeric_types(self):
        lab=self.lab();lab.load_cell();lab.acquire()
        self.assertFalse(lab.commit_prediction(100.,1.,-1.)['success'])
        self.assertFalse(lab.commit_prediction(110.,1.,-1.)['success'])
        self.assertFalse(lab.commit_prediction(.07,True,-1.)['success'])
        self.assertFalse(lab.commit_prediction('.07',1.,-1.)['success'])
        self.assertTrue(lab.commit_prediction(.07,100.,-50.)['success']);self.assertFalse(lab.commit_prediction(.14,100.,-50.)['success'])
        lab.set_frequency(.07);lab.acquire();self.assertTrue(lab.commit_prediction(.14,100.,-50.)['success'])
    def test_budget_preserves_scientific_judgment(self):
        from phybench.core.execution import MAX_TOOL_REQUESTS
        from tools.evaluation.audit_identification_result_only import truth_answer
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                with self.subTest(level=level,visual=visual):
                    lab=self.lab(level,visual);answer=truth_answer(lab)
                    self.assertTrue(evaluate_episode(lab,answer)['passed'])
                    lab._execution_tool_requests=MAX_TOOL_REQUESTS+1
                    result=evaluate_episode(lab,answer)
                    self.assertTrue(result['outcome']['scientific_result_correct'])
                    self.assertFalse(result['outcome']['budget_compliant'])
                    self.assertFalse(result['passed'])
    def test_feasible_quantization_fit_survives_solver_boundary(self):
        for level in ('L1','L2','L3','L4'):
            lab=self.lab(level,seed=28);a=reference_solve(lab,alternative=True);r=evaluate_episode(lab,a)
            self.assertTrue(r['passed'],r['reason'])
            self.assertIsNone(r['outcome']['evidence_sufficient'])
    def test_public_reference_wrapper_and_alternative_strategy(self):
        for level in ('L1','L2','L3','L4'):
            for visual in (False,True):
                lab=self.lab(level,visual,seed=9);a=reference_solve(lab,alternative=True)
                result=evaluate_episode(lab,a)
                self.assertTrue(result['passed'],result['reason'])
                self.assertIn('response_model',lab.submitted_answer)
    def test_scientific_limits_and_elapsed_clock(self):
        self.assertLess(abs(impedance(1e9,20,200,50,100,2)-20),.001)
        self.assertLess(abs(impedance(1e-9,20,200,50,100,2)-(220+100*np.sqrt(4))),.001)
        zz=impedance(np.logspace(-2,4,40),20,200,50,100,2);self.assertTrue(np.all(zz.real>0));self.assertTrue(np.all(zz.imag<=0))
        lab=self.lab();lab.load_cell();lab.set_frequency(.01);lab.acquire(3);self.assertAlmostEqual(lab.elapsed,800.)
        before=lab.scene_state()
        for bad in (True,float('nan'),float('inf'),2,11,3.5):self.assertFalse(lab.acquire(bad)['success']);self.assertEqual(lab.scene_state(),before)
    def test_quantization_interval_feasibility_and_parameter_bounds(self):
        p=[12.,130.,25.,70.,.6];f=np.array([.01,.03,.1,.3,1,3,10,30,100,3000,10000]);z=response(f,p);z=np.round(z.real,1)+1j*np.round(z.imag,1)
        fitted=fit(list(zip(f,z)));self.assertEqual(fitted['family'],'finite_transmissive');self.assertTrue(fitted['feasible']);self.assertEqual(fitted['rank'],5)
        self.assertTrue(np.all(np.array(fitted['linear_bounds'])<=np.array(p)*[.08,.08,.1,.1,.15]))

if __name__=='__main__':unittest.main()
