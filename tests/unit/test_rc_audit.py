"""Current original-state and actual terminal-state circuit acceptance."""
import copy,tempfile,unittest
from phybench.tasks.rc_circuit_fault import robot_free as api
from phybench.tasks.rc_circuit_fault.model import response,METER_OHM
from tests.unit.current_contract_fixtures import evaluate_fixture
class RCAuditTests(unittest.TestCase):
    def test_nonlinear_response_obeys_current_balance(self):
        r,source,c,g,q=22000.,4.5,.001,1e-8,2e-6
        for t in (0.1,5.,20.,90.):
            v=response(r,source,0,t,c,g,q);dt=1e-4
            derivative=(response(r,source,0,t+dt,c,g,q)-response(r,source,0,t-dt,c,g,q))/(2*dt)
            self.assertAlmostEqual(c*derivative,(source-v)/r-g*v-v/METER_OHM-q*v*v,places=11)
        self.assertLess(response(r,0,2,10,c,g,q),2)
    def test_history_irrelevant_actual_state_required(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=17,output_dir=d,difficulty='L4');api.reference_solve(lab)
            a=copy.deepcopy(lab.submitted_answer);lab.records=[];lab.resistance_records=[];lab._displayed=[];a['measurements']={'foreign':'id'}
            a.pop('measurement_assessment',None)
            r=evaluate_fixture(lab,a);self.assertTrue(r['passed']);self.assertIsNone(r['outcome']['evidence_sufficient'])
            lab._model.q=1e-6;self.assertFalse(evaluate_fixture(lab,a)['passed'])
    def test_fractional_wait_is_transactional(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d,difficulty='L4');lab.start_cycle('charge')
            state=lab.scene_state();self.assertFalse(lab.wait(.15)['success']);self.assertEqual(state,lab.scene_state())
            self.assertTrue(lab.wait(.1)['success'])
if __name__=='__main__':unittest.main()
