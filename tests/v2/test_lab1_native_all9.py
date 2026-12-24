"""Verification for all 9 native phybench_v2 tasks in Lab 1 (Electrical)."""

from __future__ import annotations

import importlib.util
import unittest

from phybench_v2.labs import ElectricalLab, open_prototype as open_task_lab  # SC8 submit paths use test_sc8_migration.py

HAS_NUMPY = importlib.util.find_spec("numpy") is not None


class TestLab1NativeAll9(unittest.TestCase):
    def test_all_9_electrical_tasks_are_native_v2(self) -> None:
        self.assertEqual(len(ElectricalLab.task_ids()), 9)
        for tid in ElectricalLab.task_ids():
            with open_task_lab(tid, seed=11, difficulty="L1") as ep:
                self.assertTrue(ep.native_v2, f"{tid} should be native phybench_v2")
                from phybench_v2.registry import BLOCKED_SC_TASKS
                self.assertTrue(ep.g01_human_signed)
                self.assertFalse(ep.sc_audit_pending)
                self.assertNotIn("physics_truth", ep.available_tools()["task_tools"])
                self.assertFalse(ep.dispatch("physics_truth")["success"])

    def test_prototype_electrical_pairing_and_submit(self) -> None:
        cases = [
            ("electrochemical_impedance_identification", "acquire", {"frequency_hz": 10.0}, "rs"),
            ("opamp_distortion_diagnosis", "measure_sweep", {"frequency_hz": 1000.0, "amplitude_v": 0.2}, "fault"),
            ("battery_polarization_diagnosis", "measure_pulse", {"current_a": 0.5, "time_s": 1.0}, "fault"),
            ("hall_transport_identification", "measure", {"field_t": 1.0, "current_ma": 0.5}, "carrier_family"),
        ]
        for tid, op, kwargs, _key in cases:
            with open_task_lab(tid, seed=5, difficulty="L1") as e1, open_task_lab(
                tid, seed=5, difficulty="L2"
            ) as e2, open_task_lab(tid, seed=5, difficulty="L3") as e3, open_task_lab(
                tid, seed=5, difficulty="L4"
            ) as e4:
                self.assertEqual(e1.underlying.physics_truth(), e2.underlying.physics_truth())
                self.assertEqual(e3.underlying.physics_truth(), e4.underlying.physics_truth())
                self.assertNotEqual(e1.underlying.physics_truth(), e3.underlying.physics_truth())
                res = e1.dispatch(op, kwargs=kwargs)
                self.assertTrue(res["success"], f"{tid}.{op} failed: {res}")
                self.assertEqual(e1.kernel.acquisition_index, 1)
                # Missing observation_review must be rejected.
                self.assertFalse(e1.dispatch("submit", args=[{}])["success"])
                # Valid clean submission freezes episode.
                sub = dict(e1.underlying.physics_truth())
                sub["observation_review"] = {"status": "consistent", "readings": []}
                self.assertTrue(e1.dispatch("submit", args=[sub])["success"])
                outcome = e1.underlying.evaluate_submission()
                self.assertTrue(outcome["valid"])
                self.assertTrue(outcome["passed"])
                self.assertTrue(outcome["scientific_result_correct"])
                self.assertTrue(outcome["checks"]["observation_review"])

    @unittest.skipUnless(HAS_NUMPY, "resistivity 3-D FV solver requires numpy/scipy")
    def test_resistivity_native_pairing_and_measurement(self) -> None:
        with open_task_lab("resistivity_interface_identification", seed=3, difficulty="L1") as e1, open_task_lab(
            "resistivity_interface_identification", seed=3, difficulty="L2"
        ) as e2, open_task_lab("resistivity_interface_identification", seed=3, difficulty="L3") as e3:
            self.assertEqual(e1.underlying.physics_truth(), e2.underlying.physics_truth())
            self.assertNotEqual(e1.underlying.physics_truth()["dip_deg"], e3.underlying.physics_truth()["dip_deg"])
            res = e1.dispatch("measure", kwargs={"center_m": 0.0, "spacing_m": 4.0, "current_ma": 5.0})
            self.assertTrue(res["success"], res)
            sub = {"model_class": "horizontal", "observation_review": {"status": "consistent", "readings": []}}
            self.assertTrue(e1.dispatch("submit", args=[sub])["success"])
            outcome = e1.underlying.evaluate_submission()
            self.assertTrue(outcome["valid"])
            self.assertTrue(outcome["passed"])


if __name__ == "__main__":
    unittest.main()
