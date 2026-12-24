"""Offline protocol tests with stubbed measurements. No numerical benchmark runs."""
import unittest
from unittest.mock import patch

from phybench_v2.tasks.buffer_prep import BufferPrepV2Lab
from phybench_v2.tasks.circuit import CircuitV2Lab
from phybench_v2.tasks.hysteresis_memory_identification import HysteresisV2Lab
from phybench_v2.tasks.rc_circuit_fault import RCCircuitFaultV2Lab
from phybench_v2.core.observation import DisplayChannel, DisplayEvent

CLEAN = {"status": "consistent", "readings": []}


class NativeContracts(unittest.TestCase):
    def test_public_ids_independent_of_host_label_and_unique(self):
        for cls in (CircuitV2Lab, BufferPrepV2Lab, RCCircuitFaultV2Lab, HysteresisV2Lab):
            a, b = [cls(seed=123, difficulty="L4", episode_id="private-L4-123") for _ in range(2)]
            self.assertRegex(a._event_id(0), r"^[0-9a-f]{32}:e000$")
            self.assertNotEqual(a._event_id(0), b._event_id(0))

    def test_malformed_is_retryable(self):
        lab = CircuitV2Lab(seed=1)
        payload = dict(emf_v=1, internal_resistance_ohm=1, polarization_ohm_per_a=0,
                       observation_review=CLEAN)
        for change in ({"emf_v": True}, {"emf_v": "bad"}, {"emf_v": 10**400},
                       {"observation_review": {}}, {"observation_review": {"status": "questioned",
                                                                           "readings": []}}):
            self.assertFalse(lab.submit_and_grade({**payload, **change})["valid"])
            self.assertFalse(lab.kernel.submitted)
        self.assertEqual(lab.kernel.tool_step, 5)
        self.assertTrue(lab.set_rheostat(3)["success"])

    def test_bad_arguments_cost_one_request_not_one_acquisition(self):
        for lab, method, args in [
            (CircuitV2Lab(seed=0), "set_rheostat", (None,)),
            (BufferPrepV2Lab(seed=0), "add_titrant", (False,)),
            (RCCircuitFaultV2Lab(seed=0), "wait_and_measure", (-1,)),
            (HysteresisV2Lab(seed=0), "ramp_field", (0, float("nan"))),
        ]:
            self.assertFalse(getattr(lab, method)(*args)["success"])
            self.assertEqual((lab.kernel.tool_step, lab.kernel.acquisition_index), (1, 0))
            self.assertEqual(lab.kernel.clock_s, 0)
            self.assertTrue(lab.kernel.verify_event_chain())

    def test_no_empty_or_under_sampled_ramps(self):
        lab = HysteresisV2Lab(seed=0)
        for points in (-1, 0, 1, 2, True, 37.0, 10**9):
            self.assertFalse(lab.ramp_field(100, 1, points=points)["success"])
        self.assertEqual(lab.kernel.acquisition_index, 0)
        self.assertFalse(lab.tracker.delivered_reading_ids)

    def test_failed_event_rolls_back_material_and_receipt(self):
        lab = BufferPrepV2Lab(seed=3)
        ledger, tracker = lab.ledger, lab.tracker
        before = ledger.lot(lab.stock_acid)
        def broken(*args):
            tracker.register_event(DisplayEvent(lab.episode_id, "event", 0,
                                                (DisplayChannel("id", "ph", 5, "pH"),)))
            tracker.mark_numeric_delivered("event")
            lab._reading_ids.add("id")
            lab._anomaly_targets.add(("id", "ph"))
            return {"bad": float("nan")}
        with patch.object(lab, "_measure_ph_event", broken):
            self.assertFalse(lab.prepare_beaker()["success"])
        self.assertFalse(lab.kernel.snapshot_state()["beakers"])
        self.assertEqual(ledger.lot(lab.stock_acid), before)
        self.assertFalse(tracker.delivered_reading_ids or lab._reading_ids or lab._anomaly_targets)
        self.assertEqual(lab.kernel.acquisition_index, 0)
        self.assertTrue(lab.kernel.verify_event_chain())

    def test_buffer_submit_and_delivery_are_atomic(self):
        lab = BufferPrepV2Lab(seed=3)
        with patch.object(lab, "_measure_ph_event", return_value={}):
            self.assertTrue(lab.prepare_beaker()["success"])
        source = lab.kernel.snapshot_state()["beakers"][0]["lot_id"]
        before = lab.ledger.lot(source)
        self.assertFalse(lab.submit_and_grade({"beaker_id": 0, "observation_review": None})["valid"])
        self.assertFalse(lab.kernel.submitted)
        self.assertEqual(lab.ledger.lot(source), before)
        payload = {"beaker_id": 0, "observation_review": CLEAN}
        with patch.object(type(lab.ledger), "assert_conserved", side_effect=ValueError("aborted")):
            self.assertFalse(lab.submit_and_grade(payload)["valid"])
        self.assertFalse(lab.kernel.submitted)
        self.assertEqual(lab.ledger.lot(source), before)
        self.assertIsNone(lab.kernel.snapshot_state()["delivered_product_id"])
        with patch("phybench_v2.tasks.buffer_prep._solve_ph", return_value=5), \
             patch("phybench_v2.tasks.buffer_prep.build_result_only_outcome", return_value={}):
            lab.submit_and_grade(payload)
        self.assertTrue(lab.kernel.submitted)
        product = lab.kernel.snapshot_state()["delivered_product_id"]
        self.assertEqual(lab.ledger.lot(product).volume_ml, before.volume_ml)
        self.assertEqual(lab.ledger.lot(source).volume_ml, 0)
        self.assertFalse(lab.submit_and_grade(payload)["valid"])
        self.assertEqual(lab.kernel.snapshot_state()["delivered_product_id"], product)
        lab.ledger.assert_conserved()
