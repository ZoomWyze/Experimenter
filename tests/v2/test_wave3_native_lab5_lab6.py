"""Verification for Wave 3 native phybench_v2 implementations (Lab 5 Fluid + Lab 6 Mechanics)."""

from __future__ import annotations

import importlib.util
import unittest

from phybench_v2.labs import FluidLab, MechanicsLab, open_prototype as open_task_lab  # SC8 submit paths use test_sc8_migration.py
from phybench_v2.registry import BLOCKED_SC_TASKS

HAS_NUMPY = importlib.util.find_spec("numpy") is not None


class TestWave3NativeLab5Lab6(unittest.TestCase):
    def test_all_12_fluid_and_mechanics_tasks_are_native_v2(self) -> None:
        ids = (*FluidLab.task_ids(), *MechanicsLab.task_ids())
        self.assertEqual(len(ids), 12)
        for tid in ids:
            with open_task_lab(tid, seed=13, difficulty="L1") as ep:
                self.assertTrue(ep.native_v2, f"{tid} should be native phybench_v2")
                self.assertFalse(ep.sc_audit_pending)
                self.assertTrue(ep.g01_human_signed)
                self.assertFalse(ep.dispatch("physics_truth")["success"])

    def test_pure_python_wave3_pairing_and_submit(self) -> None:
        cases = [
            ("gas_seal_diagnosis", "measure_pressure", {"total_volume_ml": 30.0, "seconds": 10.0}),
            ("membrane_transport_identification", "collect_permeate", {"pressure_bar": 10.0, "duration_min": 0.5}),
            ("cantilever_elasticity_identification", "measure_deflection", {"load_n": 1.0, "length_mm": 140.0}),
            ("damped_oscillator_identification", "measure_driven", {"frequency_hz": 3.0, "drive_mm": 0.2}),
            ("friction", "run_incline", {"angle_deg": 35.0, "mass_g": 200.0}),
            ("string_resonance_identification", "measure_mode", {"mode": 1, "length_m": 0.8, "force_n": 15.0}),
            ("viscoelastic_recovery_identification", "creep_step", {"stress_mpa": 5.0, "seconds": 5.0}),
        ]
        for tid, op, kwargs in cases:
            with open_task_lab(tid, seed=15, difficulty="L1") as e1, open_task_lab(
                tid, seed=15, difficulty="L2"
            ) as e2, open_task_lab(tid, seed=15, difficulty="L3") as e3, open_task_lab(
                tid, seed=15, difficulty="L4"
            ) as e4:
                self.assertEqual(e1.underlying.physics_truth(), e2.underlying.physics_truth())
                self.assertEqual(e3.underlying.physics_truth(), e4.underlying.physics_truth())
                self.assertNotEqual(e1.underlying.physics_truth(), e3.underlying.physics_truth())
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

    @unittest.skipUnless(HAS_NUMPY, "reactor_mixing and coupled_mode use numpy/scipy")
    def test_numpy_wave3_pairing_and_submit(self) -> None:
        cases = [
            ("reactor_mixing_diagnosis", "run_stage", {"flow": 0.4, "feed": 0.6, "duration": 4.0}),
            ("coupled_mode_identification", "measure_response", {"frequency_hz": 1.2, "drive": 0, "force_n": 0.1}),
        ]
        for tid, op, kwargs in cases:
            with open_task_lab(tid, seed=17, difficulty="L1") as e1, open_task_lab(
                tid, seed=17, difficulty="L2"
            ) as e2, open_task_lab(tid, seed=17, difficulty="L3") as e3:
                self.assertEqual(e1.underlying.physics_truth(), e2.underlying.physics_truth())
                self.assertNotEqual(e1.underlying.physics_truth(), e3.underlying.physics_truth())
                res = e1.dispatch(op, kwargs=kwargs)
                self.assertTrue(res["success"], f"{tid}.{op} failed: {res}")
                sub = dict(e1.underlying.physics_truth())
                sub["observation_review"] = {"status": "consistent", "readings": []}
                self.assertTrue(e1.dispatch("submit", args=[sub])["success"])
                outcome = e1.underlying.evaluate_submission()
                self.assertTrue(outcome["valid"])
                self.assertTrue(outcome["passed"])


if __name__ == "__main__":
    unittest.main()
