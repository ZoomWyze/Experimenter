"""Four-level shared-parameter and unknown-structure regressions."""
import tempfile,unittest
from phybench.tasks import get_task
from phybench.tasks.venturi_meter_fault_diagnosis.model import VenturiModel
from phybench.tasks.venturi_meter_fault_diagnosis import robot_free as api
class FluidDifficultyContractTests(unittest.TestCase):
 def test_all_levels_have_identical_public_contract(self):
  with tempfile.TemporaryDirectory() as d:
   labs=[api.create_lab(seed=7,difficulty=l,output_dir=d) for l in get_task('venturi_meter_fault_diagnosis').metadata['difficulties']]
   self.assertTrue(all(l.public_setup()==labs[0].public_setup() for l in labs))
 def test_baseline_and_display_anomaly_share_physics(self):
  for seed in range(300):
   for a,b in [('L1','L2'),('L3','L4')]:
    x,y=VenturiModel(seed,a),VenturiModel(seed,b)
    self.assertEqual((x.a,x.b,x.tau,x.offset,x.curvature,x.power,x.fault),(y.a,y.b,y.tau,y.offset,y.curvature,y.power,y.fault))
 def test_local_anomaly_is_repeatable_without_changing_science(self):
  x,y=VenturiModel(3,'L3'),VenturiModel(3,'L4');different=0
  for i in range(100):
   a,b=x.display_working(i),y.display_working(i)
   self.assertEqual(b,y.display_working(i));different+=a!=b
  self.assertGreater(different,0);self.assertLess(different,25)
 def test_unknown_variants_change_static_structure(self):
  variants=set()
  for seed in range(100):
   m=VenturiModel(seed,'L3');variants.add((m.power,m.curvature>0))
   self.assertEqual(m.fault,'nonlinear_line');self.assertLessEqual(m.tau,1.)
   deviations=[(m.target(p)-p)/p for p in (500,2000)];self.assertNotAlmostEqual(*deviations)
  self.assertEqual(len(variants),4)
