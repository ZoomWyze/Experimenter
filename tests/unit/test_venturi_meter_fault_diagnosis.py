"""Dynamics, safety, and existing display texture mappings."""
import tempfile,unittest
from phybench.tasks.venturi_meter_fault_diagnosis.model import VenturiModel
from phybench.tasks.venturi_meter_fault_diagnosis import robot_free as api
from tests.unit.two_fluid_task_checks import check_display_mapping
class VenturiMeterTests(unittest.TestCase):
 def test_displayed_readings_map_to_texture_positions(self):
  check_display_mapping(self,'venturi_meter_fault_diagnosis')
 def test_semigroup_and_final_repair(self):
  a,b=VenturiModel(3,'L4'),VenturiModel(3,'L4');a.flow=b.flow=1.
  a.advance(12);b.advance(4);b.advance(8)
  self.assertAlmostEqual(a.channel,b.channel)
  with tempfile.TemporaryDirectory() as d:
   lab=api.create_lab(seed=3,output_dir=d,difficulty='L4')
   lab.set_flow(1.);before=lab.scene_state()
   self.assertFalse(lab.replace_line()['success']);self.assertEqual(before,lab.scene_state())
   lab.set_flow(0.);self.assertTrue(lab.replace_line()['success'])
   self.assertEqual(lab._model.tau,.75);self.assertEqual(lab._model.curvature,0.)
