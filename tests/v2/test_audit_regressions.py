"""Offline protocol and transaction regressions. No task evaluation."""
import unittest

from phybench_v2.core.observation import (
    DeliveryTracker, DisplayChannel, DisplayEvent, build_result_only_outcome,
    evaluate_observation_review, quantize_and_check_visibility, sparse_fault_schedule,
)
from phybench_v2.core.state import LabKernel
from phybench_v2.core.isolation import project_public_payload
from phybench_v2.materials.transactions import MaterialLedger


class ContractTests(unittest.TestCase):
    def review(self, payload, **kwargs):
        return evaluate_observation_review(payload, {("r", "v")}, episode_reading_ids={"r"}, **kwargs)

    def test_public_contract_and_duplicate(self):
        entry = {"observation": {"reading_id": "r"}, "quantity": "v", "explanation": "repeat"}
        for entries, accepted in [([entry], True), ([entry, entry], False)]:
            result = self.review({"status": "questioned", "readings": entries})
            self.assertTrue(result["valid"])
            self.assertEqual(result["passed"], accepted)

    def test_structural_validation_before_localization(self):
        unknown = {"observation": {"reading_id": "x"}, "quantity": "v"}
        for payload in [
            {"verdict": "consistent", "readings": []},
            {"status": "consistent", "readings": [], "extra": 0},
            {"status": "questioned", "readings": [unknown, {}]},
            {"status": "questioned", "readings": [dict(unknown, observation="x")]},
            {"status": "questioned", "readings": [dict(unknown, explanation=0)]},
        ]:
            self.assertFalse(self.review(payload)["valid"])

    def test_declared_alias_before_duplicate_check(self):
        entry = {"observation": {"event_id": "e"}, "quantity": "v"}
        def resolve(obs, qty):
            return ("r", qty) if obs in ({"event_id": "e"}, {"reading_id": "r"}) else None
        payload = {"status": "questioned", "readings": [entry]}
        self.assertTrue(self.review(payload, resolve=resolve)["passed"])
        payload["readings"].append(dict(entry, observation={"reading_id": "r"}))
        self.assertFalse(self.review(payload, resolve=resolve)["passed"])

    def test_public_projection_rejects_non_json_objects(self):
        for value in (object(), {1, 2}, float("nan"), {1: 2}):
            with self.assertRaises(ValueError):
                project_public_payload({"result": [value]}, frozenset({"result"}))

    def test_boolean_and_reserved_checks(self):
        for checks in [{"target": "false"}, {"budget_compliant": True}, {"observation_review": True}]:
            with self.assertRaises(ValueError):
                build_result_only_outcome(primary_checks=checks, budget_compliant=True,
                                          observation_review_result={"passed": True, "valid": True})

    def test_schedule_matches_existing_blocks(self):
        for seed in range(10):
            got = [sparse_fault_schedule(seed, "x", i) for i in range(96)]
            self.assertEqual(sum(got[:3]), 1)
            self.assertEqual([sum(got[i:i+8]) for i in range(0, 96, 8)], [1] * 12)

    def test_scale_and_saturation(self):
        for step in (0, -1, float("nan")):
            with self.assertRaises(ValueError):
                quantize_and_check_visibility(1, 2, low=0, high=1, step=step)
        result = quantize_and_check_visibility(.99, .1, low=0, high=.99, step=.1)
        self.assertEqual(result.shown_value, .99)
        self.assertFalse(result.visible_change)

    def test_delivery_cannot_be_forged_via_mutation(self):
        tracker = DeliveryTracker()
        channels = [DisplayChannel("r", "v", 1., "V")]
        tracker.register_event(DisplayEvent("ep", "e", 0, channels))
        channels.clear()
        self.assertEqual(len(tracker.replay_event("e").channels), 1)
        with self.assertRaises(AttributeError):
            tracker.delivered_reading_ids.add("r")
        with self.assertRaises(ValueError):
            tracker.on_capture_prepared("x", [("a.png", ("r",)), ("a.png", ())])


class AtomicTests(unittest.TestCase):
    def test_isolated_draft_and_event(self):
        kernel = LabKernel(episode_id="e", task_id="t")
        retained = []
        def mutate(state):
            state["x"] = [1]
            retained.append(state)
            return state
        kernel.run_action("change", mutate)
        retained[0]["x"].clear()
        kernel.events[0].payload.clear()
        self.assertEqual(kernel.snapshot_state(), {"x": [1]})
        self.assertTrue(kernel.verify_event_chain())

    def test_first_valid_freezes_budget(self):
        kernel = LabKernel(episode_id="e", task_id="t", max_requests=2)
        kernel.submit(None, lambda *_: True)
        self.assertFalse(kernel.submitted)
        kernel.submit({"answer": 1}, lambda *_: True)
        self.assertTrue(kernel.submitted)
        self.assertFalse(kernel.run_action("change", lambda _: {})["success"])
        self.assertTrue(kernel.budget_compliant)

    def test_non_roundtrippable_state_rolls_back(self):
        kernel = LabKernel(episode_id="e", task_id="t")
        for value in ({1: "ambiguous"}, ("tuple",)):
            result = kernel.run_action("set", lambda draft: draft.update(item=value))
            self.assertFalse(result["success"])
            self.assertEqual(kernel.snapshot_state(), {})
        self.assertTrue(kernel.verify_event_chain())

    def test_clock_overflow_rolls_back(self):
        kernel = LabKernel(episode_id="e", task_id="t")
        kernel.run_action("wait", lambda _: {}, advance_clock_s=1e308)
        before = kernel.state_digest()
        out = kernel.run_action("wait", lambda _: {}, advance_clock_s=1e308, is_acquisition=True)
        self.assertFalse(out["success"])
        self.assertEqual(kernel.state_digest(), before)
        self.assertEqual(kernel.acquisition_index, 0)

    def test_waste_and_lineage(self):
        ledger = MaterialLedger(episode_id="e")
        source = ledger.create_lot(kind="stock", volume_ml=8, capacity_ml=8, components_mol={"A": 1})
        vessel = ledger.create_lot(kind="vessel", volume_ml=1, capacity_ml=5)
        ledger.transfer_aliquot(source_id=source, volume_ml=2, target_id=vessel)
        self.assertEqual(ledger.lot(vessel).parent_versions, ((vessel, 0), (source, 0)))
        self.assertEqual(ledger.lot(source, 0).volume_ml, 8)
        waste = ledger.discard_waste(vessel, 1)
        with self.assertRaises(ValueError):
            ledger.deliver_product(waste)
        self.assertEqual(ledger.lot(waste).volume_ml, 1)
        self.assertEqual(ledger.lot(waste).parent_versions, ((vessel, 1),))
        ledger.assert_conserved()
