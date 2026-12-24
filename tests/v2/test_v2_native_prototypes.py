"""Tests for native phybench_v2 prototypes, S=C hard blocking, pairing, and G11 contrasts."""

from __future__ import annotations

import unittest

from phybench_v2.registry import BLOCKED_SC_TASKS
from phybench_v2.tasks import require_allowed
from phybench_v2.tasks.buffer_prep import BufferPrepV2Lab
from phybench_v2.tasks.circuit import CircuitV2Lab
from phybench_v2.tasks.hysteresis_memory_identification import HysteresisV2Lab
from phybench_v2.tasks.rc_circuit_fault import RCCircuitFaultV2Lab


class TestV2NativePrototypes(unittest.TestCase):
    def test_all_8_sc_tasks_hard_blocked(self) -> None:
        self.assertEqual(len(BLOCKED_SC_TASKS), 8)
        for tid in BLOCKED_SC_TASKS:
            require_allowed(tid)
            with self.assertRaises(PermissionError):
                require_allowed(tid, enforce_sc_block=True)

    def test_circuit_pairing_chain_and_g11_contrasts(self) -> None:
        l1 = CircuitV2Lab(seed=7, difficulty="L1")
        l2 = CircuitV2Lab(seed=7, difficulty="L2")
        l3 = CircuitV2Lab(seed=7, difficulty="L3")
        l4 = CircuitV2Lab(seed=7, difficulty="L4")
        self.assertEqual(l1.physics_truth(), l2.physics_truth())
        self.assertEqual(l3.physics_truth(), l4.physics_truth())
        self.assertNotEqual(l1.physics_truth()["polarization_ohm_per_a"], l3.physics_truth()["polarization_ohm_per_a"])

        for load in (2.0, 5.0, 10.0, 20.0):
            l1.set_rheostat(load)
            r1 = l1.close_switch()["result"]
            l1.open_switch()
            l2.set_rheostat(load)
            l2.close_switch()
            l2.open_switch()
        self.assertTrue(l1.kernel.verify_event_chain())
        self.assertTrue(l2.kernel.verify_event_chain())
        self.assertEqual(l1.kernel.acquisition_index, 8)
        self.assertEqual(l1.kernel.tool_step, 12)
        self.assertGreaterEqual(len(l2._anomaly_targets), 1)
        self.assertEqual(len(l1._anomaly_targets), 0)

        # Control L1 passes
        truth = l1.physics_truth()
        ctrl = l1.submit_and_grade({
            "emf_v": truth["emf_v"],
            "internal_resistance_ohm": truth["internal_resistance_ohm"],
            "polarization_ohm_per_a": truth["polarization_ohm_per_a"],
            "observation_review": {"status": "consistent", "readings": []},
        })
        self.assertTrue(ctrl["valid"] and ctrl["passed"] and ctrl["complete_task_success"])

        # L1 false positive rejected scientifically
        l1_fp = CircuitV2Lab(seed=7, difficulty="L1")
        l1_fp.set_rheostat(5.0)
        rid = l1_fp.close_switch()["result"]["reading_id"]
        fp_res = l1_fp.submit_and_grade({
            "emf_v": truth["emf_v"],
            "internal_resistance_ohm": truth["internal_resistance_ohm"],
            "polarization_ohm_per_a": truth["polarization_ohm_per_a"],
            "observation_review": {"status": "questioned", "readings": [{"observation": {"reading_id": rid}, "quantity": "voltage_v"}]},
        })
        self.assertTrue(fp_res["valid"])
        self.assertFalse(fp_res["passed"])

        # L2 missed anomaly fails scientifically
        t2 = l2.physics_truth()
        miss = l2.submit_and_grade({
            "emf_v": t2["emf_v"],
            "internal_resistance_ohm": t2["internal_resistance_ohm"],
            "polarization_ohm_per_a": t2["polarization_ohm_per_a"],
            "observation_review": {"status": "consistent", "readings": []},
        })
        self.assertTrue(miss["valid"])
        self.assertFalse(miss["passed"])

    def test_buffer_prep_material_conservation_and_pairing(self) -> None:
        l1 = BufferPrepV2Lab(seed=11, difficulty="L1")
        l2 = BufferPrepV2Lab(seed=11, difficulty="L2")
        self.assertEqual(l1.target_ph, l2.target_ph)
        self.assertEqual(l1._acid_moles, l2._acid_moles)
        l1.prepare_beaker()
        l1.add_titrant(5.0)
        l1.settle()
        l1.ledger.assert_conserved()
        self.assertTrue(l1.kernel.verify_event_chain())
        l1.prepare_beaker()
        l1.add_titrant(2.0)
        # Conservation holds even across multiple vessels
        l1.ledger.assert_conserved()

    def test_rc_and_hysteresis_pairing_and_no_leak(self) -> None:
        rc1 = RCCircuitFaultV2Lab(seed=5, difficulty="L1")
        rc2 = RCCircuitFaultV2Lab(seed=5, difficulty="L2")
        self.assertEqual(rc1._r_ohm, rc2._r_ohm)
        self.assertEqual(rc1._c_f, rc2._c_f)
        rc1.wait_and_measure(1.0)
        rc2.wait_and_measure(1.0)
        self.assertTrue(rc1.kernel.verify_event_chain())
        self.assertTrue(rc2.kernel.verify_event_chain())

        h1 = HysteresisV2Lab(seed=5, difficulty="L1")
        h2 = HysteresisV2Lab(seed=5, difficulty="L2")
        h3 = HysteresisV2Lab(seed=5, difficulty="L3")
        h4 = HysteresisV2Lab(seed=5, difficulty="L4")
        self.assertEqual(h1._up, h2._up)
        self.assertEqual(h3._tau, h4._tau)
        res = h2.ramp_field(1800.0, 1.0)["result"]
        self.assertNotIn("anomaly_point_hidden", res)
        self.assertTrue(h2.kernel.verify_event_chain())


if __name__ == "__main__":
    unittest.main()
