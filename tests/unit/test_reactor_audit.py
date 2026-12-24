"""Current reactor result-only histories, optional validation and input boundary."""
import tempfile,unittest
from phybench.tasks.reactor_mixing_diagnosis import robot_free as api
from tests.unit.test_diagnosis_fifth_two_result_only import answer_for,restore
class ReactorAuditTests(unittest.TestCase):
    def test_correct_answer_without_lock_or_validation(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=41,output_dir=d,difficulty='L4');a=answer_for(lab);a['measurement_assessment']={'anomaly_detected':False,'affected_readings':[]};restore(lab)
            lab.events=[];lab._displayed=[];a['measurements']={'foreign':'id'}
            self.assertTrue(api.evaluate_episode(lab,a)['passed']);self.assertIsNone(api.evaluate_episode(lab,a)['outcome']['evidence_sufficient'])
    def test_validation_only_locks_service(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=41,output_dir=d,difficulty='L4');lab.start_validation()
            self.assertFalse(lab.maintain('circulation')['success']);lab.set_feed(0);lab.inject_tracer(.2)
            self.assertTrue(lab.acquire(1)['success']);self.assertTrue(lab.drain_and_refill()['success'])
    def test_nonpositive_denominator_rejected_without_freezing(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d);a=answer_for(lab);a['pocket_resistance_coefficients']=[1,-1]
            self.assertFalse(lab.submit(**a)['success']);self.assertIsNone(lab.submitted_answer)
