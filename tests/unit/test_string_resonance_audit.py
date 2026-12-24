"""Adversarial string metrology and real receipt-hook regression tests."""
import copy,tempfile,unittest
from pathlib import Path
from phybench.core.execution import MAX_TOOL_REQUESTS
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.tasks.string_resonance_identification.robot_free import create_lab,create_visual_lab,evaluate_episode
from tools.evaluation.audit_identification_result_only import public_truth_answer, truth_answer

class StringAuditTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def test_optional_measurements_and_incorrect_science(self):
  lab = create_lab(seed=7, output_dir=self.root)
  answer = truth_answer(lab)
  for measurements in (None, [], [{'reading_id': 'invented', 'value': 999}]):
   result = evaluate_episode(lab, dict(answer, measurements=measurements))
   self.assertTrue(result['passed'])
   self.assertIsNone(result['outcome']['evidence_sufficient'])
  wrong = dict(answer, linear_density_kg_m=2 * answer['linear_density_kg_m'])
  self.assertFalse(evaluate_episode(lab, wrong)['outcome']['scientific_result_correct'])

 def test_required_review_rejects_wrong_localization(self):
  for factory in (create_lab, create_visual_lab):
   for level in ('L2', 'L4'):
    with self.subTest(track=factory.__name__, level=level):
     lab = factory(seed=7, difficulty=level, output_dir=self.root)
     for _ in range(3):
      self.assertTrue(lab.wait(2)['success'])
     answer = truth_answer(lab)
     report = answer['measurement_assessment']
     self.assertEqual(len(report['affected_readings']), 1)
     self.assertTrue(evaluate_episode(lab, answer)['passed'])
     wrong = copy.deepcopy(report)
     wrong['affected_readings'][0]['quantity'] = 'tension_n'
     result = evaluate_episode(lab, dict(answer, measurement_assessment=wrong))
     self.assertTrue(result['valid'])
     self.assertIn('measurement_diagnosis', result['failed_gates'])
 def test_visual_phase_specific_receipts_and_prepared_identity(self):
  l=create_visual_lab(seed=7,output_dir=self.root/'receipt');l.wait(2);old=l.records[-1]['ids'];args=dict(view='generator');f=dict(view='generator',image_path=str(self.root/'generator.png'));l.on_capture_prepared('observe',args,f);l.wait(2);l.on_model_images_selected('observe',args,[f]);self.assertEqual(l._evidence_receipts,set());l.on_model_inputs_delivered();self.assertEqual(l._evidence_receipts,set(old[:3]))
  for view,count in (('string_phase_0_table',25),('string_phase_90_table',25),('overview',0),('string_profile',0)):
   before=len(l._evidence_receipts);args=dict(view=view);f=dict(view=view,image_path=str(self.root/(view+'.png')));l.on_capture_prepared('observe',args,f);l.on_model_images_selected('observe',args,[f]);l.on_model_inputs_delivered();self.assertEqual(len(l._evidence_receipts)-before,count)
  with self.assertRaises(ValueError):l.reference_readings()
 def test_nonfinite_closed_and_budget(self):
  lab = create_lab(seed=7, output_dir=self.root)
  answer = truth_answer(lab)
  for value in (True, float('nan'), float('inf')):
   result = evaluate_episode(lab, dict(answer, linear_density_kg_m=value))
   self.assertEqual(result['status'], 'invalid')
  self.assertTrue(dispatch(public_tools(lab), dict(name='submit', args=[],
                                                   kwargs=public_truth_answer(lab, answer)))['success'])
  with self.assertRaises(ValueError):
   lab.wait(2)
  lab = create_lab(seed=8, output_dir=self.root)
  lab._execution_tool_requests = MAX_TOOL_REQUESTS + 1
  result = evaluate_episode(lab, truth_answer(lab))
  self.assertTrue(result['outcome']['scientific_result_correct'])
  self.assertFalse(result['outcome']['budget_compliant'])
  self.assertFalse(result['passed'])

if __name__=='__main__':unittest.main()
