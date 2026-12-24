from tests.unit.diagnosis_result_cases import assert_diagnosis_case
"""Regression cases for pilot evidence semantics and strict submission types."""
import copy
import importlib
import math
import tempfile
import unittest
from pathlib import Path


class SixPilotAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.fixtures = {}
        for task in ('ph_meter_fault', 'rc_circuit_fault', 'refraction'):
            api = importlib.import_module(f'phybench.tasks.{task}.robot_free')
            lab = api.create_lab(seed=0, difficulty='L1', output_dir=Path(cls.tmp.name)/task)
            api.reference_solve(lab)
            cls.fixtures[task] = (api, lab)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_numeric_strings_booleans_and_nonfinite_values_are_invalid(self):
        # Refraction now submits a response_model; its non-finite expression
        # validation is exercised by the response-model contract tests.
        for task, field in (('ph_meter_fault','corrected_sample_ph'), ('rc_circuit_fault','capacitance_uf')):
            api, lab = self.fixtures[task]
            for value in (str(lab.submitted_answer[field]), True, float('nan'), float('inf'), 10**400, -10**400):
                with self.subTest(task=task, value=value):
                    answer = copy.deepcopy(lab.submitted_answer)
                    answer[field] = value
                    result = api.evaluate_episode(lab, answer)
                    self.assertFalse(result['valid'])
                    self.assertFalse(result['outcome']['scientific_result_correct'])
                    self.assertIsNone(result['outcome']['evidence_sufficient'])

    def test_diagnostic_labels_match_original_fault(self):
        assert_diagnosis_case(self,'ph_meter_fault','label')

    def test_ph_public_submit_does_not_coerce_invalid_numeric_types(self):
        assert_diagnosis_case(self,'ph_meter_fault','invalid')

    def test_actual_connector_still_must_be_healthy(self):
        assert_diagnosis_case(self,'rc_circuit_fault','terminal')

    def test_visual_report_cannot_use_unreceived_instrument_values(self):
        from phybench.core.outcomes import event_diagnostics
        api = importlib.import_module('phybench.tasks.rc_circuit_fault.robot_free')
        lab = api.create_visual_lab(seed=0, difficulty='L1', output_dir=Path(self.tmp.name)/'unreceived')
        lab.reset_capacitor()
        answer = dict(measurements=[{key:row[key] for key in ('reading_id','instrument','value','unit')}
                                    for row in lab._displayed])
        report = event_diagnostics(lab, answer, {'capacitor_v':.0005})
        self.assertEqual(report['reading_accuracy'], 0.)


if __name__=='__main__':
    unittest.main()
