"""Current amplifier function answer, initial truth and optional histories."""
import copy,tempfile,unittest
from phybench.tasks.opamp_distortion_diagnosis import robot_free as api
from tests.unit.test_diagnosis_fourth_two_result_only import answer_for,restore
class OpampAuditTests(unittest.TestCase):
    def test_histories_and_bad_reports_never_gate_science(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=42,output_dir=d,difficulty='L4');api.reference_solve(lab)
            a=copy.deepcopy(lab.submitted_answer);lab.acquisitions=[]
            for report in (None,False,{'foreign':'id'},['invented']):
                a['measurements']=report;r=api.evaluate_episode(lab,a)
                self.assertTrue(r['passed']);self.assertIsNone(r['outcome']['evidence_sufficient'])
    def test_optional_validation_locks_repairs_without_diagnosis(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=42,output_dir=d);self.assertTrue(lab.start_validation()['success']);lab.power_off()
            self.assertFalse(lab.replace_module('feedback')['success'])
    def test_unknown_response_and_inverse_polynomial_validity(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d,difficulty='L3');a=answer_for(lab);restore(lab)
            a['inverse_gain_squared_coefficients']=[1.,-4.,1.]
            self.assertFalse(api.evaluate_episode(lab,a)['valid'])
