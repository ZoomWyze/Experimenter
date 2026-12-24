"""Verification for Wave 2 native phybench_v2 implementations (Lab 2 Optics + Lab 3 Thermal)."""

from __future__ import annotations

import unittest

from phybench_v2.labs import OpticsLab, ThermalLab, open_prototype as open_task_lab  # SC8 submit paths use test_sc8_migration.py
from phybench_v2.registry import BLOCKED_SC_TASKS


class TestWave2NativeLab2Lab3(unittest.TestCase):
    def test_all_10_optics_and_thermal_tasks_are_native_v2(self) -> None:
        ids = (*OpticsLab.task_ids(), *ThermalLab.task_ids())
        self.assertEqual(len(ids), 10)
        for tid in ids:
            with open_task_lab(tid, seed=7, difficulty="L1") as ep:
                self.assertTrue(ep.native_v2, f"{tid} should be native phybench_v2")
                self.assertFalse(ep.sc_audit_pending)
                self.assertTrue(ep.g01_human_signed)
                self.assertFalse(ep.dispatch("physics_truth")["success"])

    def test_wave2_pairing_acquisition_and_submit(self) -> None:
        cases = [
            ("bell_correlation_identification", "acquire", {"alpha_deg": 0.0, "beta_deg": 22.5, "exposure_s": 2.0}),
            ("double_slit_geometry_identification", "measure_intensity", {"wavelength_nm": 500, "distance_m": 1.0, "y_mm": 1.0}),
            ("photoelectric_effect_identification", "measure_current", {"frequency_hz": 6.5e14, "voltage_v": 0.5, "intensity": 0.8}),
            ("powder_lattice_identification", "scan", {"start_deg": 20.0, "stop_deg": 80.0}),
            ("refraction", "measure_ray", {"incident_angle_deg": 30.0, "wavelength_nm": 532}),
            ("calorimeter_fault_diagnosis", "heat_and_wait", {"power_w": 20.0, "seconds": 30.0}),
            ("calorimetry", "read_temperature", {"seconds_after_mixing": 0.0}),
            ("thermal_conductivity_identification", "measure_profile", {"power_w": 10.0}),
        ]
        for tid, op, kwargs in cases:
            with open_task_lab(tid, seed=9, difficulty="L1") as e1, open_task_lab(
                tid, seed=9, difficulty="L2"
            ) as e2, open_task_lab(tid, seed=9, difficulty="L3") as e3, open_task_lab(
                tid, seed=9, difficulty="L4"
            ) as e4:
                self.assertEqual(e1.underlying.physics_truth(), e2.underlying.physics_truth())
                self.assertEqual(e3.underlying.physics_truth(), e4.underlying.physics_truth())
                self.assertNotEqual(e1.underlying.physics_truth(), e3.underlying.physics_truth())
                if tid == "calorimetry":
                    self.assertTrue(e1.dispatch("mix")["success"])
                res = e1.dispatch(op, kwargs=kwargs)
                self.assertTrue(res["success"], f"{tid}.{op} failed: {res}")
                self.assertEqual(e1.kernel.acquisition_index, 1)
                self.assertFalse(e1.dispatch("submit", args=[{}])["success"])
                sub = dict(e1.underlying.physics_truth())
                sub["observation_review"] = {"status": "consistent", "readings": []}
                self.assertTrue(e1.dispatch("submit", args=[sub])["success"])
                outcome = e1.underlying.evaluate_submission()
                self.assertTrue(outcome["valid"])
                self.assertTrue(outcome["passed"])
                self.assertTrue(outcome["scientific_result_correct"])


if __name__ == "__main__":
    unittest.main()
