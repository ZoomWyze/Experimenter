import math
import unittest

from phybench.tasks.refraction.model import RefractionModel, WAVELENGTHS_NM


class RefractionModelTests(unittest.TestCase):
    def test_l1_is_constant_and_l3_has_normal_dispersion(self):
        linear = RefractionModel(seed=4, difficulty="L1")
        self.assertEqual(
            {round(linear.refractive_index(wavelength), 10) for wavelength in WAVELENGTHS_NM},
            {round(linear.refractive_index(650), 10)},
        )

        dispersive = RefractionModel(seed=4, difficulty="L3")
        self.assertGreater(dispersive.refractive_index(450), dispersive.refractive_index(532))
        self.assertGreater(dispersive.refractive_index(532), dispersive.refractive_index(650))
        self.assertEqual(dispersive.truth()["model_family"], "cauchy_dispersion")

    def test_solution_obeys_snell_law_and_has_consistent_geometry(self):
        model = RefractionModel(seed=2, difficulty="L1")
        solution = model.solve(
            incident_angle_deg=45,
            wavelength_nm=532,
            incident_side="air_to_medium",
        )
        expected = math.sin(math.radians(45))
        measured = solution.medium_refractive_index * math.sin(
            math.radians(solution.refracted_angle_deg)
        )
        self.assertAlmostEqual(expected, measured, places=10)
        self.assertLess(solution.incident_segment[0][0], 0)
        self.assertLess(solution.incident_segment[0][1], 0)
        self.assertGreater(solution.reflected_segment[1][0], 0)
        self.assertLess(solution.reflected_segment[1][1], 0)
        self.assertGreater(solution.transmitted_segment[1][0], 0)
        self.assertGreater(solution.transmitted_segment[1][1], 0)

    def test_medium_to_air_can_produce_total_internal_reflection(self):
        model = RefractionModel(seed=0, difficulty="L1")
        solution = model.solve(
            incident_angle_deg=75,
            wavelength_nm=650,
            incident_side="medium_to_air",
        )
        self.assertTrue(solution.total_internal_reflection)
        self.assertIsNone(solution.refracted_angle_deg)
        self.assertIsNone(solution.transmitted_segment)

    def test_seeded_truth_is_reproducible(self):
        first = RefractionModel(seed=11, difficulty="L3").truth()
        second = RefractionModel(seed=11, difficulty="L3").truth()
        different = RefractionModel(seed=12, difficulty="L3").truth()
        self.assertEqual(first, second)
        self.assertNotEqual(first["cauchy_a"], different["cauchy_a"])


if __name__ == "__main__":
    unittest.main()
