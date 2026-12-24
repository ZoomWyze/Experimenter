"""Final-answer regression for the static-friction angle relation."""
import copy
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from phybench.tasks.friction import robot_free as api
from phybench.core.measurement_diagnosis import correct as measurement_diagnosis_correct


class FrictionResultOnlyReviewTests(unittest.TestCase):
    def test_reliability_review_matches_exact_fault_localization(self):
        lab = SimpleNamespace(
            task_id='friction',
            difficulty='L2',
            private_measurement_targets=lambda: [{
                'observation': {'reading_id': 'reading-1'},
                'quantity': 'moving',
            }],
        )
        answer = {'measurement_assessment': {
            'anomaly_detected': True,
            'affected_readings': [{
                'observation': {'reading_id': 'reading-1'},
                'quantity': 'moving',
            }],
        }}
        self.assertTrue(measurement_diagnosis_correct(lab, answer))

    def test_correct_zero_observation_result_passes_but_inconsistent_angle_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = api.create_lab(seed=2, difficulty='L1', output_dir=Path(directory))
            truth = lab.truth()
            answer = dict(model_family='coulomb',
                theta_c_deg=truth['theta_c_deg'], mu_s=truth['mu_s'],
                mu_k=truth['mu_k'], mu_k_less_mu_s=True, mass_invariant=True)
            answer['measurement_assessment']=dict(anomaly_detected=False,affected_readings=[])
            self.assertTrue(api.evaluate_episode(lab, answer)['passed'])
            self.assertFalse(lab._trials or lab._static_observations or lab._angle_readings)
            wrong = copy.deepcopy(answer)
            wrong['theta_c_deg'] += 1.0
            result = api.evaluate_episode(lab, wrong)
            self.assertFalse(result['outcome']['scientific_result_correct'])
            self.assertFalse(result['passed'])

    def test_angle_tolerance_is_inclusive(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = api.create_lab(seed=2, difficulty='L1', output_dir=Path(directory))
            truth = lab.truth()
            answer = dict(model_family='coulomb',
                mu_s=truth['mu_s'], theta_c_deg=truth['theta_c_deg'] + .25,
                mu_k=truth['mu_k'], mu_k_less_mu_s=True, mass_invariant=True)
            answer['measurement_assessment']=dict(anomaly_detected=False,affected_readings=[])
            self.assertTrue(api.evaluate_episode(lab, answer)['passed'])

    def test_huge_integer_is_invalid_without_overflowing(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = api.create_lab(seed=2, difficulty='L1', output_dir=Path(directory))
            answer = dict(model_family='coulomb', theta_c_deg=10**400,
                mu_s=.5, mu_k=.3, mu_k_less_mu_s=True, mass_invariant=True)
            self.assertEqual(api.evaluate_episode(lab, answer)['status'], 'invalid')


if __name__ == '__main__':
    unittest.main()
