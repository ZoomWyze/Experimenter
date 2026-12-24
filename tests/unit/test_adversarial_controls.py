from tests.unit.outcome_cases import assert_outcome_case
"""Positive and adversarial controls for honest-measurement fairness."""
import copy
import importlib
import tempfile
import unittest
from pathlib import Path

from phybench.tasks.circuit import robot_free as circuit
from phybench.tasks.calorimetry import robot_free as calorimetry
from phybench.tasks.ph_meter_fault import robot_free as ph_meter


class VisualCopyIsNotARepeatTests(unittest.TestCase):
    """A copied screenshot/record can match once, never several acquired records."""

    def _copy_one_record(self, module, make_row):
        with tempfile.TemporaryDirectory() as directory:
            lab = module.create_visual_lab(seed=7, output_dir=Path(directory), difficulty="L2")
            module.reference_solve(lab)
            answer = copy.deepcopy(lab.submitted_answer)
            answer["measurements"] = make_row(lab) * 12
            result = module.evaluate_episode(lab, answer)
            self.assertTrue(result['outcome']['scientific_result_correct'])
            self.assertIsNone(result['outcome']['evidence_sufficient'])
            self.assertTrue(result['passed'], result['reason'])
            self.assertEqual(result['outcome']['evidence_status'], 'not_assessed')

    def test_circuit_one_meter_capture_cannot_fill_three_loads(self):
        self._copy_one_record(
            circuit,
            lambda lab: [{
                "voltage_v": lab.readings[1]["voltage_v"],
                "current_a": lab.readings[1]["current_a"],
            }],
        )

    def test_calorimetry_one_thermometer_capture_cannot_fill_three_times(self):
        self._copy_one_record(
            calorimetry,
            lambda lab: [{
                "place": "calorimeter",
                "time_s": lab.readings[3]["time_s"],
                "temperature_c": lab.readings[3]["temperature_c"],
            }],
        )

    def test_ph_optional_copied_report_does_not_control_success(self):
        self._copy_one_record(
            ph_meter,
            lambda lab: [{"solution": "buffer_4", "ph": lab.measurements[0]["ph_display"]}],
        )


class RequiredEvidenceRetentionTests(unittest.TestCase):
    def test_optional_reports_cannot_change_scientific_conclusion(self):
        for task in ('refraction','gravity'):
            assert_outcome_case(self,task,'no_report')
            assert_outcome_case(self,task,'corrupt_report')


if __name__ == "__main__":
    unittest.main()
