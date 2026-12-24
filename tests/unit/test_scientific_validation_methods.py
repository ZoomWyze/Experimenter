"""Synthetic checks for task-agnostic scientific validation utilities."""
import unittest

import numpy as np
import pytest

from tools.evaluation.scientific_validation.methods import (
    baseline_compare, finite_difference_jacobian, local_identifiability,
    parameter_recovery, propagate_uncertainty,
)

pytestmark = pytest.mark.scientific


class ScientificValidationMethodTests(unittest.TestCase):
    def test_shared_parameter_recovery_uses_all_observations_and_reports_local_rank(self):
        x = np.linspace(-2, 2, 12)
        expected = np.array([1.4, -0.25])
        observed = expected[0] + expected[1] * x
        result = parameter_recovery(lambda p: p[0] + p[1] * x, observed,
                                    [1., 0.], ([-5., -5.], [5., 5.]),
                                    sigma=np.full(x.shape, .01), parameter_scales=[1., .5])
        self.assertTrue(result['success'])
        np.testing.assert_allclose(result['parameters'], expected, atol=1e-8)
        self.assertTrue(result['identifiability']['locally_full_column_rank'])
        self.assertIn('not a proof', result['identifiability']['limitation'])

    def test_jacobian_uncertainty_and_held_out_comparison(self):
        point = np.array([2., 3.])
        function = lambda p: np.array([p[0] * p[1], p[0] + p[1]])
        jacobian = finite_difference_jacobian(function, point)
        np.testing.assert_allclose(jacobian, [[3., 2.], [1., 1.]], rtol=1e-6)
        result = propagate_uncertainty(jacobian, np.diag([.01, .04]))
        self.assertEqual(len(result['standard_uncertainties']), 2)
        comparison = baseline_compare([1., 2.], [0., 3.], [1., 2.], sigma=.1,
                                      corrected_held_out=[4.], observed_held_out=[4.1])
        self.assertGreater(comparison['baseline_standardized_rms'], 0.)
        self.assertEqual(comparison['corrected_standardized_max_abs'], 0.)
        self.assertAlmostEqual(comparison['corrected_held_out_max_abs_error'], .1)


if __name__ == '__main__':
    unittest.main()
