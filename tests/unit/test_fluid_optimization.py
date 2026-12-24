"""Public zero-correction sign and optional calibration history."""
import tempfile,unittest
from phybench.tasks.venturi_meter_fault_diagnosis import robot_free as api
from phybench.tasks.venturi_meter_fault_diagnosis.contract import INSTRUMENT_HELP
from tests.unit.test_diagnosis_next_two_result_only import answer_for,restore
class FluidOptimizationTests(unittest.TestCase):
 def test_public_normal_specification_and_correction_sign(self):
  self.assertIn('0.5..1 s',INSTRUMENT_HELP)
  with tempfile.TemporaryDirectory() as d:
   lab=api.create_lab(seed=4,difficulty='L1',output_dir=d);original=lab._model.offset
   self.assertTrue(lab.zero_meter(25.)['success']);self.assertEqual(lab._model.offset,original-25.)
 def test_unsettled_collections_do_not_gate_final_science(self):
  with tempfile.TemporaryDirectory() as d:
   lab=api.create_lab(seed=1,difficulty='L4',output_dir=d);a=answer_for(lab);restore(lab)
   lab.collections=[{'since_step_at_start':0.,'ids':['foreign']}]
   self.assertTrue(api.evaluate_episode(lab,a)['passed'])
