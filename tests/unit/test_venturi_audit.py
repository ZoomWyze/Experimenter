"""Whole-domain curve error and optional diagnosis semantics."""
import tempfile,unittest
import numpy as np
from phybench.tasks.venturi_meter_fault_diagnosis import robot_free as api
from phybench.tasks.venturi_meter_fault_diagnosis.evaluator import curve_error
from tests.unit.test_diagnosis_next_two_result_only import answer_for,restore
class VenturiAuditTests(unittest.TestCase):
 def test_optional_notebook_and_foreign_reports(self):
  with tempfile.TemporaryDirectory() as d:
   lab=api.create_lab(seed=42,output_dir=d,difficulty='L4')
   answer=answer_for(lab)
   self.assertTrue(lab.record_diagnosis('normal',['foreign'])['success'])
   restore(lab);answer['measurements']={'foreign':'untrusted'};answer['reasoning']=False
   self.assertTrue(lab.submit(**answer)['success'])
   result=api.evaluate_episode(lab,lab.submitted_answer)
   self.assertTrue(result['passed']);self.assertIsNone(result['outcome']['evidence_sufficient'])
   lab._model.tau=10.
   self.assertFalse(api.evaluate_episode(lab,answer)['passed'])
 def test_curve_extrema_are_not_endpoint_only(self):
  # 20*x*(L-x) vanishes at endpoints but exceeds 2 Pa in between.
  L=2500/3500
  a=[0.,3500+20*L,-20.,0.];b=[0.,3500.,0.,0.]
  self.assertGreater(curve_error(a,b),2.)
  self.assertAlmostEqual(curve_error(a,b),20*L*L/4)
  rng=np.random.default_rng(32)
  for _ in range(20):
   a=rng.normal(0,100,4);b=rng.normal(0,100,4)
   dense=max(abs(np.polynomial.polynomial.polyval(np.linspace(0,L,10001),a-b)))
   self.assertAlmostEqual(curve_error(a,b),dense,places=5)
