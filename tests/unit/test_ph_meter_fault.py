"""pH model and display regressions for the current 5.0 contract."""
import tempfile,unittest
from phybench.tasks.ph_meter_fault import robot_free as api
from phybench.tasks.ph_meter_fault.model import PhMeterFaultModel as Model,SOLUTIONS
from phybench.tasks import get_task
from tests.unit.outcome_cases import assert_outcome_case
class PhMeterModelTests(unittest.TestCase):
    def test_affine_known_family_and_monotone_unknown_curve(self):
        labels=set();signs=set()
        for seed in range(40):
            a=Model(seed=seed,difficulty='L1');labels.add(a.fault_type);self.assertEqual(a.curvature,0)
            b=Model(seed=seed,difficulty='L3');signs.add(b.curvature>0)
            self.assertTrue(.02<=abs(b.curvature)<=.035)
            self.assertGreater(b.slope-6*abs(b.curvature),0)
            for s in SOLUTIONS:self.assertTrue(0<=b.display(s,0)<=14)
        self.assertEqual(labels,{'none','offset','slope','offset_and_slope'});self.assertEqual(signs,{True,False})
    def test_ideal_readings_only_quantized(self):
        for level in ('L1','L3'):
            for seed in range(20):
                m=Model(seed=seed,difficulty=level)
                for s in SOLUTIONS:self.assertAlmostEqual(m.response(m.true_ph(s)),m.display(s,0),delta=.00500001)
    def test_classification(self):
        for x,y,label in [(.5,1,'offset'),(0,.9,'slope'),(.4,.9,'offset_and_slope'),(.01,1.005,'none')]:
            self.assertEqual(api.classify_fault(x,y),label)
class PhMeterReferenceTests(unittest.TestCase):
    def test_registered_four_levels_reference(self):
        for l in get_task('ph_meter_fault').metadata['difficulties']:
            with tempfile.TemporaryDirectory() as d:
                lab=api.create_lab(seed=17,difficulty=l,output_dir=d);api.reference_solve(lab)
                self.assertTrue(api.evaluate_episode(lab,lab.submitted_answer)['passed'])
    def test_fresh_aliquot_limit_does_not_change_current_display(self):
        with tempfile.TemporaryDirectory() as d:
            lab=api.create_lab(seed=3,output_dir=d)
            for _ in range(20):self.assertTrue(lab.measure('sample')['success'])
            state=lab.scene_state();self.assertFalse(lab.measure('sample')['success']);self.assertEqual(state,lab.scene_state())
    def test_optional_report_and_wrong_result(self):
        for case in ('no_report','corrupt_report','no_hypothesis','wrong_result'):assert_outcome_case(self,'ph_meter_fault',case)
if __name__=='__main__':unittest.main()
