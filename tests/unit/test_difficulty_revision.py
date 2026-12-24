from tests.unit.outcome_cases import assert_outcome_case
"""Adversarial checks for the revised scientific evidence contracts."""
import copy
import tempfile
import unittest
from pathlib import Path

from phybench.tasks.calorimetry import robot_free as calorimetry
from phybench.tasks.rc_circuit_fault import robot_free as rc
from phybench.tasks.spectral_mixture_prep import robot_free as spectral
from phybench.tasks.titration import robot_free as titration


class DifficultyRevisionTests(unittest.TestCase):
    def solved(self, task, level='L1', seed=0):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        lab = task.create_lab(seed=seed, difficulty=level, output_dir=Path(directory.name))
        task.reference_solve(lab)
        return lab, copy.deepcopy(lab.submitted_answer)

    def test_calorimetry_cannot_use_peak_as_adiabatic_rise(self):
        lab, answer = self.solved(calorimetry)
        baseline = (lab._model.acid_c + lab._model.base_c) / 2
        answer['response_model']['constants']['rise'] = max(r['temperature_c'] for r in lab.readings) - baseline
        self.assertFalse(calorimetry.evaluate_episode(lab, answer)['passed'])

    def test_unreported_cooling_measurements_do_not_count(self):
        lab, answer = self.solved(calorimetry)
        answer.pop('measurements', None)
        self.assertTrue(calorimetry.evaluate_episode(lab, answer)['passed'])

    def test_correct_product_has_no_prescribed_dilution_count(self):
        assert_outcome_case(self,'spectral_mixture_prep','no_report')

    def test_rc_offset_diagnosis_has_no_prescribed_zero_reading(self):
        assert_outcome_case(self,'rc_circuit_fault','no_report')

    def test_titration_wrong_endpoint_cannot_hide_behind_other_scores(self):
        lab, answer = self.solved(titration)
        answer['response_model']['constants']['strong'] *= 2
        self.assertFalse(titration.evaluate_episode(lab, answer)['passed'])

    def test_ph_anomaly_is_moderate_and_does_not_change_chemistry(self):
        with tempfile.TemporaryDirectory() as directory:
            for seed in range(100):
                lab = titration.create_lab(seed=seed, difficulty='L2', output_dir=Path(directory))
                self.assertGreaterEqual(abs(lab._fault_offset), .18)
                self.assertLessEqual(abs(lab._fault_offset), .35)
