"""NMR localization, finite result, budget and frame-delivery tests."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from phybench.core.execution import MAX_TOOL_REQUESTS
from phybench.tasks.nmr_mixture_identification.robot_free import create_lab,create_visual_lab,reference_solve,evaluate_episode
from tools.evaluation.audit_identification_result_only import truth_answer


class NmrAuditTests(unittest.TestCase):
 def setUp(self):
  folder = tempfile.TemporaryDirectory()
  self.addCleanup(folder.cleanup)
  self.root = Path(folder.name)
  self.tmp = folder

 def test_result_and_reliability_are_both_required(self):
  lab = create_lab(seed=7, difficulty='L2', output_dir=self.root)
  reference_solve(lab)
  answer = lab.submitted_answer
  self.assertTrue(evaluate_episode(lab, answer)['passed'])
  optional = dict(answer, measurements=[{'reading_id': 'invented'}], predictions=[])
  self.assertTrue(evaluate_episode(lab, optional)['passed'])
  missing = copy.deepcopy(answer)
  del missing['measurement_assessment']
  self.assertFalse(evaluate_episode(lab, missing)['valid'])
  wrong = dict(answer, measurement_assessment=dict(anomaly_detected=False, affected_readings=[]))
  self.assertEqual(evaluate_episode(lab, wrong)['failed_gates'], ['measurement_diagnosis'])
  wrong = copy.deepcopy(answer)
  wrong['response_model']['outputs']['integrals'] = '[0,0,0,0,0,0]'
  result = evaluate_episode(lab, wrong)
  self.assertTrue(result['valid'])
  self.assertEqual(result['failed_gates'], ['quantitative_relationship_integrals'])

 def test_native_parameter_types_and_graph_validation(self):
  lab = create_lab(seed=7, output_dir=self.root)
  answer = truth_answer(lab)
  self.assertTrue(evaluate_episode(lab, answer)['passed'])
  for value in (True, '0.3', None, float('nan'), float('inf')):
   wrong = copy.deepcopy(answer)
   wrong['components'][0]['fraction'] = value
   result = evaluate_episode(lab, wrong)
   self.assertFalse(result['valid'])
   json.dumps(result, allow_nan=False)
  wrong = copy.deepcopy(answer)
  wrong['components'][0]['edges'][2] = wrong['components'][0]['edges'][0]
  self.assertFalse(evaluate_episode(lab, wrong)['valid'])

 def test_budget_preserves_scientific_result_and_submission_is_frozen(self):
  lab = create_lab(seed=7, output_dir=self.root)
  reference_solve(lab)
  with self.assertRaises(ValueError):
   lab.acquire()
  lab._execution_tool_requests = MAX_TOOL_REQUESTS + 1
  result = evaluate_episode(lab, lab.submitted_answer)
  self.assertTrue(result['outcome']['scientific_result_correct'])
  self.assertFalse(result['outcome']['budget_compliant'])
  self.assertFalse(result['passed'])

 def test_visual_selected_delivered_current_event_only(self):
  l=create_visual_lab(seed=7,output_dir=self.tmp.name);l.acquire();ids=set(l.events[-1]['reading_ids']);frame=dict(view='correlation_map',image_path=str(Path(self.tmp.name)/'a.png'))
  l.on_capture_prepared('acquire',{},frame);l.acquire();l.on_model_images_selected('acquire',{},[frame]);self.assertFalse(l._evidence_receipts);l.on_model_inputs_delivered();self.assertEqual(l._evidence_receipts,ids)
  for view,select in [('spectrum',True),('overview',True),('sample_rack',True),('correlation_map',False)]:
   l=create_visual_lab(seed=7,output_dir=self.tmp.name);l.acquire();f=dict(view=view,image_path=str(Path(self.tmp.name)/'b.png'));l.on_capture_prepared('acquire',{},f);l.on_model_images_selected('acquire',{},[f] if select else []);l.on_model_inputs_delivered();self.assertFalse(l._evidence_receipts)
 def test_visual_numeric_bypass_and_explicit_oracle(self):
  l=create_visual_lab(seed=7,output_dir=self.tmp.name);r=l.acquire();self.assertTrue(all('value' not in row for row in r['observation']['readings']));self.assertFalse(l.read_instruments()['success'])
  with self.assertRaises(ValueError):l.reference_readings()
  self.assertFalse(l._evidence_receipts);l.privileged_reference_readings();self.assertTrue(l._display_oracle);self.assertEqual(len(l._evidence_receipts),6)
