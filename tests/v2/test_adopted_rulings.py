"""Tests verifying the adopted G01 engineering rulings (2026-12-23)."""

from __future__ import annotations

import unittest

from phybench_v2.registry import BLOCKED_SC_TASKS
from phybench_v2.tasks.rc_diagnosis_v2 import RCDiagnosisV2Lab


class TestAdoptedG01Rulings(unittest.TestCase):
    def test_rc_diagnosis_v2_decoupled_source_gain_across_axes(self) -> None:
        gains = {d: RCDiagnosisV2Lab(seed=17, difficulty=d).source_gain for d in ("L1", "L2", "L3", "L4")}
        self.assertEqual(len(set(gains.values())), 1)

    def test_rc_diagnosis_v2_healthy_no_repair_and_interlocks(self) -> None:
        healthy = RCDiagnosisV2Lab(seed=5, difficulty="L1", fault_override="none")
        self.assertTrue(healthy.is_healthy_terminal())
        out = healthy.submit_and_grade({"initial_fault": "none", "observation_review": {"status": "consistent", "readings": []}})
        self.assertTrue(out["valid"] and out["passed"] and out["complete_task_success"])

        leak = RCDiagnosisV2Lab(seed=6, difficulty="L3")
        self.assertFalse(leak.is_healthy_terminal())
        self.assertTrue(leak.replace_component("capacitor")["success"])
        self.assertTrue(leak.is_healthy_terminal())
        self.assertTrue(leak.start_validation()["success"])
        self.assertFalse(leak.replace_component("resistor")["success"])
        res = leak.submit_and_grade({"initial_fault": "nonlinear_leakage", "observation_review": {"status": "consistent", "readings": []}})
        self.assertTrue(res["valid"] and res["passed"])

    def test_rc_diagnosis_v2_isolated_ohmmeter_separates_contact(self) -> None:
        lab = RCDiagnosisV2Lab(seed=9, difficulty="L1", fault_override="poor_contact")
        ohm = lab.read_isolated_ohmmeter()["result"]["resistance_ohm"]
        self.assertAlmostEqual(ohm, lab._r, delta=0.2)
        self.assertGreater(lab._contact_ohm, 0.0)

    def test_registered_rc_source_gain_decoupled(self) -> None:
        from phybench_v2.tasks.rc_diagnosis_v2 import RCDiagnosisV2Lab
        gains = {d: RCDiagnosisV2Lab(seed=19, difficulty=d).source_gain for d in ("L1", "L2", "L3", "L4")}
        self.assertEqual(len(set(gains.values())), 1)

    def test_ammeter_and_all_8_sc_tasks_remain_blocked(self) -> None:
        self.assertIn("ammeter_calibration_fault", BLOCKED_SC_TASKS)
        self.assertEqual(len(BLOCKED_SC_TASKS), 8)


if __name__ == "__main__":
    unittest.main()
