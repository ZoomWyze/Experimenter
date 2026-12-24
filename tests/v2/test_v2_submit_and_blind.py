"""Unit tests for completed RC & hysteresis v2 submit/grade contracts and hold_field."""

from __future__ import annotations

import unittest

from phybench_v2.tasks.hysteresis_memory_identification import HysteresisV2Lab
from phybench_v2.tasks.rc_circuit_fault import RCCircuitFaultV2Lab


class TestV2SubmitContracts(unittest.TestCase):
    def test_rc_submit_and_grade_contrasts(self) -> None:
        lab = RCCircuitFaultV2Lab(seed=3, difficulty="L1")
        r = lab.wait_and_measure(1.0)["result"]
        bad = lab.submit_and_grade({"r_ohm": True, "c_f": lab._c_f, "g_s": lab._g_s, "q_a_v2": 0.0,
                                    "observation_review": {"status": "consistent", "readings": []}})
        self.assertFalse(bad["valid"])
        self.assertFalse(lab.kernel.submitted)

        fp = lab.submit_and_grade({
            "r_ohm": lab._r_ohm, "c_f": lab._c_f, "g_s": lab._g_s, "q_a_v2": 0.0,
            "observation_review": {"status": "questioned", "readings": [{"observation": {"reading_id": r["reading_id"]}, "quantity": "capacitor_v"}]},
        })
        self.assertTrue(fp["valid"])
        self.assertFalse(fp["passed"])

        lab2 = RCCircuitFaultV2Lab(seed=3, difficulty="L1")
        lab2.wait_and_measure(1.0)
        ok = lab2.submit_and_grade({
            "r_ohm": lab2._r_ohm, "c_f": lab2._c_f, "g_s": lab2._g_s, "q_a_v2": 0.0,
            "observation_review": {"status": "consistent", "readings": []},
        })
        self.assertTrue(ok["valid"] and ok["passed"] and ok["complete_task_success"])

    def test_hysteresis_hold_field_and_submit(self) -> None:
        l1 = HysteresisV2Lab(seed=4, difficulty="L1")
        l3 = HysteresisV2Lab(seed=4, difficulty="L3")
        l1.ramp_field(1800.0, 0.2)
        h1 = l1.hold_field(2.0)["result"]["series"]
        l3.ramp_field(1800.0, 0.2)
        h3 = l3.hold_field(2.0)["result"]["series"]
        # Rate-independent L1 stays flat during hold; relaxing L3 evolves in time
        self.assertEqual(h1[0]["flux_density_t"], h1[-1]["flux_density_t"])
        self.assertNotEqual(h3[0]["flux_density_t"], h3[-1]["flux_density_t"])

        # Opaque reading IDs must not expose difficulty or seed labels
        rid = h3[0]["reading_id"]
        self.assertNotIn("L3", rid)
        self.assertNotIn("hyst", rid.lower())

        ok = l3.submit_and_grade({
            "up_fields": list(l3._up),
            "down_fields": list(l3._down),
            "component_t": l3._w,
            "tau_s": l3._tau,
            "response_family": "relaxing",
            "observation_review": {"status": "consistent", "readings": []},
        })
        self.assertTrue(ok["valid"] and ok["passed"] and ok["complete_task_success"])


if __name__ == "__main__":
    unittest.main()
