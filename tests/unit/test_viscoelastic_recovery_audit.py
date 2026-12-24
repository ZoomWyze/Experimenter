"""Observable controls, receipt timing, reporting tolerance and recovery regressions."""
import copy,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from phybench.tasks.viscoelastic_recovery_identification import robot_free as task
from phybench.tasks.viscoelastic_recovery_identification.inference import KEYS,LIMITS,ACTIVE,same_history,baseline_exclusion
from phybench.tasks.viscoelastic_recovery_identification.model import predict
from phybench.tasks.viscoelastic_recovery_identification.evidence import assess,data
from phybench.robot_free.evidence_receipts import received
from tests.unit.current_contract_fixtures import evaluate_fixture

class RecoveryAuditTests(unittest.TestCase):
 def lab(self,level='L1',visual=False,seed=7):
  d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
  return (task.create_visual_lab if visual else task.create_lab)(seed=seed,difficulty=level,output_dir=Path(d.name))
 def solved(self,level='L1',visual=False,seed=7):
  l=self.lab(level,visual,seed);return l,task.reference_solve(l,submit=False)
 def gates(self,l,a):return {c['id']:c['passed'] for c in task.evaluate_episode(l,a)['outcome']['evidence_checks']}
 def test_optional_records_do_not_gate_science(self):
  from tests.unit.identification_contract_cases import contract_case
  contract_case(self, 'viscoelastic_recovery_identification', 'report')
 def test_reporting_boundary_boxes(self):
  for level,seed in (('L1',7),('L2',7),('L3',6),('L3',7)):
   l,a=self.solved(level,seed=seed);a.update(l.truth())
   for k in ACTIVE[a['response_family']]:
    for sign in (-1,1):
     b=copy.deepcopy(a);b[k]+=sign*LIMITS[k]*.99999
     self.assertTrue(evaluate_fixture(l,b)['passed'],(level,seed,k,sign))
 def test_required_review_and_localization(self):
  from tests.unit.identification_contract_cases import contract_case
  contract_case(self, 'viscoelastic_recovery_identification', 'review')
 def test_wrong_scientific_parameters_fail(self):
  from tests.unit.identification_contract_cases import contract_case
  contract_case(self, 'viscoelastic_recovery_identification', 'science')
 def test_receipt_requires_delivered_gauge(self):
  l=self.lab(visual=True);l.set_force(.5);l.acquire();ids=l.events[0]['reading_ids'];args={'view':'overview'};frame=dict(view='overview',image_path=str(l.frame_dir/'overview.png'))
  l.on_capture_prepared('observe',args,frame);l.on_model_images_selected('observe',args,[frame]);l.on_model_inputs_delivered();self.assertFalse(any(received(l,i) for i in ids))
  args={'view':'displacement_gauge'};frame=dict(view='displacement_gauge',image_path=str(l.frame_dir/'gauge.png'));l.on_capture_prepared('observe',args,frame);l.wait(1);l.acquire();new=l.events[-1]['reading_ids'];l.on_model_images_selected('observe',args,[frame]);self.assertFalse(any(received(l,i) for i in ids));l.on_model_inputs_delivered();self.assertTrue(all(received(l,i) for i in ids));self.assertFalse(any(received(l,i) for i in new))
 def test_receipts_are_optional_for_scientific_result(self):
  from tests.unit.identification_contract_cases import contract_case
  contract_case(self, 'viscoelastic_recovery_identification', 'receipt')
 def test_prediction_history_is_optional(self):
  from tests.unit.identification_contract_cases import contract_case
  contract_case(self, 'viscoelastic_recovery_identification', 'prediction')
 def test_invalid_fields_and_submission_freeze(self):
  from tests.unit.identification_contract_cases import contract_case
  contract_case(self, 'viscoelastic_recovery_identification', 'validity')
 def test_evidence_does_not_read_hidden_model_or_anomaly(self):
  l,a=self.solved('L2');before=assess(l,a);del l._model
  for e in l.events:e.pop('anomaly')
  self.assertEqual(before,assess(l,a))
 def test_independent_fit_detects_inconsistent_exploration(self):
  l,a=self.solved();l.wait(10);l.acquire();l._displayed[-1]['value']+=.01
  checks,_=assess(l,a)
  self.assertFalse(next(c['passed'] for c in checks if c['id']=='common_recovery_model'))
 def test_budget_preserves_scientific_result(self):
  l,a=self.solved()
  for _ in range(201):l.wait(float('nan'))
  r=evaluate_fixture(l,a)
  self.assertTrue(r['outcome']['scientific_result_correct']);self.assertIsNone(r['outcome']['evidence_sufficient']);self.assertFalse(r['passed']);json.dumps(r,allow_nan=False)
 def test_equivalent_history_and_public_domain_exclusion(self):
  self.assertTrue(same_history(dict(time=4,history=[(0,.03),(0,.02),(2,0)]),dict(time=4,history=[(0,.05)])))
  for level in ('L1','L3'):
   l,a=self.solved(level);events=data(l,{r['reading_id'] for r in l._displayed});proof=baseline_exclusion([e for e in events if e['specimen']==0]);self.assertEqual(proof['excluded'],level=='L3');self.assertFalse(proof['unresolved'])
 def test_reference_uses_public_numeric_responses(self):
  l=self.lab('L2')
  class PublicOnly:
   visual_only=False
   def __getattr__(self,name):
    if name.startswith('_') or name in ('truth','reference_readings','privileged_reference_readings','events','scene_state','predictions','difficulty','seed'):raise AssertionError(name)
    return getattr(l,name)
  a=task.reference_solve.__wrapped__(PublicOnly(),submit=False);self.assertTrue(evaluate_fixture(l,a)['passed'])
 def test_no_hypothesis_route_and_same_public_setup(self):
  for level in ('L1','L2','L3'):
   l=self.lab(level);a=task.reference_solve(l,alternative=True);self.assertFalse(l._hypotheses);self.assertTrue(task.evaluate_episode(l,a)['passed']);self.assertEqual(l.public_setup(),self.lab().public_setup())
