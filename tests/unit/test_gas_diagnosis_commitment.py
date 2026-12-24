"""Old commitment payloads never gate a correct final diagnosis."""
import copy,tempfile,unittest
from phybench.tasks.gas_seal_diagnosis.robot_free import GasLab,GasVisualLab
from phybench.tasks.gas_seal_diagnosis.evaluator import evaluate_episode
from tests.unit.test_diagnosis_next_two_result_only import answer_for,restore
class CommitmentTests(unittest.TestCase):
 def test_diagnosis_counterexamples_both_tracks(self):
  for cls in (GasLab,GasVisualLab):
   with tempfile.TemporaryDirectory() as d:
    lab=cls(seed=3,difficulty='L4',output_dir=d);answer=answer_for(lab);restore(lab)
    for payload in ('','unsupported prose','{"initial_seal_status":"sealed"}','[]','{"evidence_reading_ids":["foreign"]}'):
     lab._transcript=[{'type':'tool_call','name':'state_hypothesis','sequence':999,'arguments':{'prediction':payload}}]
     self.assertTrue(evaluate_episode(lab,answer)['passed'])
    bad=copy.deepcopy(answer);bad['initial_seal_status']='sealed'
    self.assertFalse(evaluate_episode(lab,bad)['passed'])
