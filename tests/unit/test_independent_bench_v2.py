"""Regression tests for failures found in the recorded two-bench model matrix."""
import copy
import json
import tempfile
import unittest

from phybench.tasks.string_resonance_identification.robot_free import StringLab, StringVisualLab
from phybench.tasks.string_resonance_identification.reference_agent import reference_solve
from phybench.tasks.string_resonance_identification.evaluator import evaluate_episode
from phybench.tasks.gas_seal_diagnosis.robot_free import GasLab
from phybench.tasks.gas_seal_diagnosis.reference_agent import reference_solve as gas_reference
from phybench.tasks.gas_seal_diagnosis.evaluator import evaluate_episode as gas_evaluate


class EvidenceNotebookTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def make(self, visual=False):
        return (StringVisualLab if visual else StringLab)(seed=7, difficulty='L2',output_dir=self.temp.name)

    @staticmethod
    def values(lab, sample=0):
        rows=lab.reference_readings()[sample*53:(sample+1)*53]
        return dict(sample_id=sample,frequency_hz=rows[0]['value'],tension_n=rows[1]['value'],
                    length_m=rows[2]['value'],displacement_0_mm=[r['value'] for r in rows[3:28]],
                    displacement_90_mm=[r['value'] for r in rows[28:53]])

    def test_complete_evidence_fits_incremental_budget_and_replays(self):
        lab=self.make(); reference_solve(lab)
        self.assertTrue(evaluate_episode(lab,lab.submitted_answer)['passed'])
        calls=[e for e in lab.transcript if e['type']=='tool_call']
        self.assertLessEqual(len(calls),200)
        # 53 raw rows need not be repeated verbosely in the final model output.
        notebook=[e for e in calls if e['name']=='record_acquisition']
        self.assertEqual(len(notebook),23)
        self.assertLess(max(len(json.dumps(e['arguments'])) for e in notebook),1300)
        fresh=self.make()
        for e in calls:
            self.assertTrue(getattr(fresh,e['name'])(**e['arguments'])['success'])
        self.assertEqual(lab.submitted_answer,fresh.submitted_answer)
        self.assertTrue(evaluate_episode(fresh,fresh.submitted_answer)['passed'])

    def test_notebook_does_not_copy_truth_or_offer_correctness_feedback(self):
        lab=self.make(True); lab.wait(2)
        args=self.values(lab);args['frequency_hz']=-999
        args['displacement_0_mm']=[999.]*25
        result=lab.record_acquisition(**args)
        self.assertTrue(result['success'])
        self.assertEqual(result['observation']['readings'],[])
        self.assertIsNone(lab.capture_request('record_acquisition',args,result))
        lab.submit(.0015,'within_nominal',[],'test')
        self.assertEqual(lab.submitted_answer['measurements'][0]['value'],-999)
        self.assertFalse(evaluate_episode(lab,lab.submitted_answer)['passed'])
        self.assertEqual(len(lab._displayed),53)

    def test_invalid_transcriptions_are_atomic_and_corrections_keep_history(self):
        lab=self.make();lab.wait(2);original=self.values(lab)
        self.assertTrue(lab.record_acquisition(**original)['success'])
        saved=copy.deepcopy(lab._notebook)
        for key,value in [('sample_id',True),('sample_id',9),('displacement_0_mm',[0]*24),
                          ('frequency_hz',float('nan')),('length_m',True)]:
            args=copy.deepcopy(original);args[key]=value
            self.assertFalse(lab.record_acquisition(**args)['success'])
            self.assertEqual(lab._notebook,saved)
        corrected=copy.deepcopy(original);corrected['frequency_hz']+=.2
        self.assertTrue(lab.record_acquisition(**corrected)['success'])
        self.assertEqual(lab._notebook[0][0]['value'],corrected['frequency_hz'])
        self.assertEqual(len(lab.records),1)
        self.assertGreater(len(lab.transcript),4)


class GasStageEvidenceTests(unittest.TestCase):
 def test_later_vent_does_not_change_original_or_seal_result(self):
  from tests.unit.test_diagnosis_next_two_result_only import answer_for,restore
  with tempfile.TemporaryDirectory() as d:
   lab=GasLab(seed=7,difficulty='L4',output_dir=d);a=answer_for(lab);restore(lab)
   lab.set_isolation_valve('open');lab.set_isolation_valve('closed')
   self.assertTrue(gas_evaluate(lab,a)['passed'])
 def test_opening_hypothesis_is_optional(self):
  from tests.unit.test_diagnosis_next_two_result_only import answer_for,restore
  with tempfile.TemporaryDirectory() as d:
   lab=GasLab(seed=7,difficulty='L4',output_dir=d);a=answer_for(lab);restore(lab)
   self.assertFalse(any(e.get('name')=='state_hypothesis' for e in lab.transcript))
   self.assertTrue(gas_evaluate(lab,a)['passed'])
 def test_validation_phase_does_not_replace_actual_terminal_check(self):
  from tests.unit.test_diagnosis_next_two_result_only import answer_for,restore
  with tempfile.TemporaryDirectory() as d:
   lab=GasLab(seed=7,difficulty='L4',output_dir=d);a=answer_for(lab);restore(lab)
   lab.start_validation();self.assertTrue(gas_evaluate(lab,a)['passed'])
   lab._model.k=1e-9;self.assertFalse(gas_evaluate(lab,a)['passed'])
