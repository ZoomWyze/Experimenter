"""Current result-only semantics for optional pH reports and cleared histories."""
import copy,tempfile,unittest
from phybench.tasks.ph_meter_fault import robot_free as api
from tests.unit.current_contract_fixtures import evaluate_fixture
class PhAuditTests(unittest.TestCase):
    def test_reports_history_and_receipts_do_not_control_success(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=17,output_dir=d,difficulty='L4');api.reference_solve(lab)
            answer=copy.deepcopy(lab.submitted_answer);lab._measurements=[];lab._displayed=[]
            answer.pop('measurement_assessment',None)
            for report in (None,False,{'foreign':'id'},['invented']):
                answer['measurements']=report;r=evaluate_fixture(lab,answer)
                self.assertTrue(r['passed']);self.assertIsNone(r['outcome']['evidence_sufficient'])
            answer['response_coefficients'][0]+=.1;self.assertFalse(evaluate_fixture(lab,answer)['passed'])
    def test_zero_evidence_has_no_prediction_tool(self):
        from phybench.robot_free.isolation import public_tools
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d,difficulty='L3')
            self.assertNotIn('record_prediction',public_tools(lab))
if __name__=='__main__':unittest.main()
