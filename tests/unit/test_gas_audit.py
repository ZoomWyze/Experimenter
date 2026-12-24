"""Original law and real repair survive removal of all historical evidence gates."""
import copy,tempfile,unittest
from phybench.tasks.gas_seal_diagnosis import robot_free as api
from tests.unit.test_diagnosis_next_two_result_only import answer_for,restore
class GasAuditTests(unittest.TestCase):
 def test_history_and_notes_cannot_change_final_science(self):
  with tempfile.TemporaryDirectory() as d:
   lab=api.create_lab(seed=17,output_dir=d,difficulty='L4')
   answer=answer_for(lab);restore(lab)
   lab.records.clear();lab.vents.append(1000)
   for notes in (None,[],{'made_up':'foreign'},False):
    a=copy.deepcopy(answer);a['measurements']=notes
    result=api.evaluate_episode(lab,a)
    self.assertTrue(result['passed']);self.assertIsNone(result['outcome']['evidence_sufficient'])
   answer['leak_conductance_coefficients'][1]=0.
   self.assertFalse(api.evaluate_episode(lab,answer)['passed'])
 def test_terminal_conductance_boundary(self):
  with tempfile.TemporaryDirectory() as d:
   lab=api.create_lab(seed=17,output_dir=d,difficulty='L3')
   a=answer_for(lab);lab._model.beta=0.;lab._model.k=1e-12
   self.assertTrue(api.evaluate_episode(lab,a)['passed'])
   lab._model.k=1.00001e-12
   self.assertFalse(api.evaluate_episode(lab,a)['passed'])
