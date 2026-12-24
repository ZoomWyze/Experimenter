"""C01-C04 regression tests for src/phybench_v2/ (stdlib unittest only)."""

from __future__ import annotations

import ast
import pathlib
import unittest

from phybench_v2.core.isolation import audit_environment_vars, project_public_payload
from phybench_v2.core.observation import (
    DeliveryTracker,
    DisplayChannel,
    DisplayEvent,
    build_result_only_outcome,
    evaluate_observation_review,
    quantize_and_check_visibility,
    sparse_fault_schedule,
)
from phybench_v2.core.state import LabKernel, Port
from phybench_v2.core.streams import build_streams
from phybench_v2.materials import MaterialLedger
from phybench_v2.registry import (
    BLOCKED_SC_TASKS,
    NEEDS_EC_FIX_TASKS,
    load_formal_50_ids,
    task_implementation_allowed,
)


class TestStreamsAndPairingC01(unittest.TestCase):
    def test_l1_l2_and_l3_l4_pair_independently(self) -> None:
        s1 = build_streams(42, "circuit", "L1")
        s2 = build_streams(42, "circuit", "L2")
        s3 = build_streams(42, "circuit", "L3")
        s4 = build_streams(42, "circuit", "L4")

        self.assertEqual(s1.base_rng.random(), s2.base_rng.random())
        self.assertEqual(s1.noise_rng.random(), s2.noise_rng.random())
        self.assertEqual(s3.base_rng.random(), s4.base_rng.random())
        self.assertEqual(s3.mechanism_rng.random(), s4.mechanism_rng.random())
        # Anomaly stream never depends on hidden difficulty.
        a = [s1.anomaly_rng.random(), s2.anomaly_rng.random(), s3.anomaly_rng.random(), s4.anomaly_rng.random()]
        self.assertEqual(len(set(a)), 1)

    def test_perturbing_one_salt_does_not_perturb_other_streams(self) -> None:
        ref = build_streams(7, "buffer_prep", "L3")
        pert = build_streams(7, "buffer_prep", "L3", anomaly_salt="anom-alt")
        self.assertEqual(ref.base_rng.random(), pert.base_rng.random())
        self.assertEqual(ref.mechanism_rng.random(), pert.mechanism_rng.random())
        self.assertEqual(ref.noise_rng.random(), pert.noise_rng.random())
        self.assertNotEqual(ref.anomaly_rng.random(), pert.anomaly_rng.random())


class TestKernelStateC01(unittest.TestCase):
    def test_acquisition_index_separated_from_tool_step_and_rollback(self) -> None:
        k = LabKernel(episode_id="ep1", task_id="circuit", max_requests=5, initial_state={"v": 1.0})
        r_ctrl = k.run_action("set_load", lambda s: s.update({"load": 8.0}) or {"load": 8.0})
        self.assertTrue(r_ctrl["success"])
        self.assertIsNone(r_ctrl["acquisition_index"])
        self.assertEqual(k.tool_step, 1)
        self.assertEqual(k.acquisition_index, 0)

        before = k.state_digest()
        r_fail = k.run_action("bad_op", lambda s: (s.update({"v": 99.0}), (_ for _ in ()).throw(ValueError("boom"))), is_acquisition=True)
        self.assertFalse(r_fail["success"])
        self.assertEqual(k.state_digest(), before)
        self.assertEqual(k.acquisition_index, 0)
        self.assertEqual(k.tool_step, 2)

        r_acq = k.run_action("acquire", lambda s: {"reading": s["v"]}, is_acquisition=True, advance_clock_s=1.5)
        self.assertTrue(r_acq["success"])
        self.assertEqual(r_acq["acquisition_index"], 0)
        self.assertEqual(k.acquisition_index, 1)
        self.assertEqual(k.clock_s, 1.5)
        self.assertTrue(k.verify_event_chain())

        k.run_action("noop1", lambda s: {})
        k.run_action("noop2", lambda s: {})
        r_over = k.run_action("over", lambda s: {})
        self.assertFalse(r_over["success"])
        self.assertTrue(r_over.get("budget_exceeded"))
        self.assertFalse(k.budget_compliant)
        self.assertTrue(k.verify_event_chain())

    def test_port_validation(self) -> None:
        p = Port("load_ohm", "ohm", 2.0, 20.0)
        self.assertEqual(p.validate(8), 8.0)
        with self.assertRaises(ValueError):
            Port("bad", "ohm", float("nan"), 20.0)
        with self.assertRaises(ValueError):
            Port("bad", "ohm", 20.0, 2.0)
        with self.assertRaises(ValueError):
            p.validate(True)
        with self.assertRaises(ValueError):
            p.validate(float("nan"))
        with self.assertRaises(ValueError):
            p.validate(1.0)

    def test_non_json_result_rolls_back_before_event_commit(self) -> None:
        k = LabKernel(episode_id="ep1", task_id="circuit", initial_state={"v": 1.0})
        before = k.state_digest()
        result = k.run_action(
            "bad_result",
            lambda state: state.update({"v": 2.0}) or {"unserializable": object()},
            is_acquisition=True,
            advance_clock_s=1.0,
        )
        self.assertFalse(result["success"])
        self.assertEqual(k.state_digest(), before)
        self.assertEqual(k.acquisition_index, 0)
        self.assertEqual(k.clock_s, 0.0)
        self.assertEqual(len(k.events), 1)
        self.assertEqual(k.events[0].kind, "error")
        self.assertTrue(k.verify_event_chain())

        with self.assertRaises(ValueError):
            k.run_action("bad_clock", lambda state: {}, advance_clock_s=float("inf"))

    def test_invalid_submission_can_retry_but_valid_submission_freezes_episode(self) -> None:
        k = LabKernel(episode_id="ep1", task_id="circuit", initial_state={"value": 1})
        invalid = k.submit({"answer": None}, lambda payload, state: False)
        self.assertTrue(invalid["success"])
        self.assertFalse(invalid["result"]["valid"])
        self.assertFalse(k.submitted)

        valid = k.submit({"answer": 42}, lambda payload, state: payload.get("answer") == 42)
        self.assertTrue(valid["success"])
        self.assertTrue(k.submitted)
        frozen_state = k.snapshot_state()
        after_submit = k.run_action("mutate", lambda state: state.update({"value": 2}) or {})
        self.assertFalse(after_submit["success"])
        self.assertEqual(k.snapshot_state(), frozen_state)
        self.assertTrue(k.verify_event_chain())


class TestObservationAndIsolationC02(unittest.TestCase):
    def test_persistent_sparse_fault_schedule(self) -> None:
        hits = [i for i in range(40) if sparse_fault_schedule(123, "circuit", i)]
        # At least 1 in [0, 2] and recurring across blocks of 8.
        self.assertEqual(sum(1 for h in hits if h < 3), 1)
        self.assertGreaterEqual(len(hits), 5)

    def test_quantization_clamp_and_saturation_visibility_guard(self) -> None:
        # Saturated absorbance (R-38): clean & perturbed both clamp to 1.5 / HIGH -> not visible!
        sat = quantize_and_check_visibility(
            1.6, 0.18, step=0.001, low=0.0, high=1.5, status_fn=lambda v: "HIGH" if v >= 1.5 else "OK"
        )
        self.assertEqual(sat.clean_value, 1.5)
        self.assertEqual(sat.shown_value, 1.5)
        self.assertEqual(sat.clean_status, "HIGH")
        self.assertEqual(sat.shown_status, "HIGH")
        self.assertFalse(sat.visible_change)

        # Normal reading where anomaly changes quantized value -> visible.
        vis = quantize_and_check_visibility(0.42, 0.18, step=0.001, low=0.0, high=1.5)
        self.assertTrue(vis.visible_change)
        self.assertNotEqual(vis.clean_value, vis.shown_value)

    def test_delivery_tracker_three_phase_and_replay_idempotency(self) -> None:
        dt = DeliveryTracker()
        ev = DisplayEvent(
            episode_id="ep1",
            event_id="e0",
            acquisition_index=0,
            channels=(
                DisplayChannel("ep1:r0", "voltage", 1.42, "V", view="meter"),
                DisplayChannel("ep1:r1", "current", 0.18, "A", view="ammeter"),
            ),
        )
        dt.register_event(ev)
        with self.assertRaises(ValueError):
            dt.register_event(
                DisplayEvent(
                    episode_id="ep1",
                    event_id="e1",
                    acquisition_index=1,
                    channels=(DisplayChannel("ep1:r0", "voltage", 1.4, "V"),),
                )
            )
        with self.assertRaises(ValueError):
            dt.on_capture_prepared("unknown", [("bad.png", ("other:r0",))])
        dt.on_capture_prepared("cap0", [("f0.png", ("ep1:r0",)), ("f1.png", ("ep1:r1",))])
        dt.on_model_images_selected("cap0", {"f0.png"})
        self.assertEqual(dt.delivered_reading_ids, set())
        dt.on_model_inputs_delivered()
        self.assertEqual(dt.delivered_reading_ids, {"ep1:r0"})
        # Replay returns frozen event without mutating receipts.
        self.assertEqual(dt.replay_event("e0"), ev)
        # Discarded capture never marks delivered.
        dt.on_capture_prepared("cap1", [("f1.png", ("ep1:r1",))])
        dt.on_model_images_selected("cap1", {"f1.png"})
        dt.on_model_images_discarded()
        dt.on_model_inputs_delivered()
        self.assertEqual(dt.delivered_reading_ids, {"ep1:r0"})

    def test_observation_review_and_result_only_outcome(self) -> None:
        ep_ids = {"ep1:r0", "ep1:r1"}
        # Zero-sampling valid scientific result on clean episode passes.
        rev_ok = evaluate_observation_review({"status": "consistent", "readings": []}, set(), episode_reading_ids=ep_ids)
        out = build_result_only_outcome(primary_checks={"model_ok": True}, observation_review_result=rev_ok, budget_compliant=True)
        self.assertTrue(out["passed"])
        self.assertIsNone(out["evidence_sufficient"])

        # Missing/malformed review -> invalid submission.
        rev_bad = evaluate_observation_review(None, set(), episode_reading_ids=ep_ids)
        out_bad = build_result_only_outcome(primary_checks={"model_ok": True}, observation_review_result=rev_bad, budget_compliant=True)
        self.assertFalse(out_bad["valid"])
        self.assertEqual(out_bad["status"], "invalid_submission")

        # Cross-episode localization -> valid but failed.
        rev_cross = evaluate_observation_review(
            {"status": "questioned", "readings": [{"observation": {"reading_id": "other:r0"}, "quantity": "voltage"}]},
            {("ep1:r0", "voltage")},
            episode_reading_ids=ep_ids,
        )
        self.assertTrue(rev_cross["valid"])
        self.assertFalse(rev_cross["passed"])

        # Over-budget preserves scientific boolean.
        out_over = build_result_only_outcome(primary_checks={"model_ok": True}, observation_review_result=rev_ok, budget_compliant=False)
        self.assertTrue(out_over["scientific_result_correct"])
        self.assertFalse(out_over["complete_task_success"])

        # Empty primary checks must raise evaluator error.
        with self.assertRaises(ValueError):
            build_result_only_outcome(primary_checks={}, observation_review_result=rev_ok, budget_compliant=True)

    def test_isolation_whitelist_and_env_audit(self) -> None:
        clean = project_public_payload({"voltage_v": 1.2, "unit": "V"}, frozenset({"voltage_v", "unit"}))
        self.assertEqual(clean, {"voltage_v": 1.2, "unit": "V"})
        with self.assertRaises(ValueError):
            project_public_payload({"voltage_v": 1.2, "extra": 0}, frozenset({"voltage_v"}))
        with self.assertRaises(ValueError):
            project_public_payload({"tolerance": 0.05}, frozenset({"tolerance"}))
        with self.assertRaises(ValueError):
            project_public_payload(
                {"display": {"channels": [{"private_oracle_value": 9.0}]}},
                frozenset({"display"}),
            )
        self.assertEqual(
            audit_environment_vars({"PATH": "/bin", "PHYBENCH_HIDDEN_MU_S": "0.3", "PHYBENCH_TITRATION_DIFFICULTY": "L3"}),
            ["PHYBENCH_HIDDEN_MU_S", "PHYBENCH_TITRATION_DIFFICULTY"],
        )
        self.assertEqual(
            audit_environment_vars({"phybench_hidden_mu_s": "0.3", "path": "/bin"}),
            ["phybench_hidden_mu_s"],
        )


class TestMaterialLedgerC03(unittest.TestCase):
    def test_conserved_mix_aliquot_waste_product_and_atomic_rejection(self) -> None:
        ledger = MaterialLedger(episode_id="ep1")
        stock = ledger.create_lot(kind="stock", volume_ml=100.0, capacity_ml=250.0, components_mol={"acid": 0.01})
        beaker = ledger.create_lot(kind="vessel", volume_ml=20.0, capacity_ml=50.0, components_mol={"water": 1.0})

        # Transfer within capacity succeeds and tracks lineage.
        ledger.transfer_aliquot(source_id=stock, volume_ml=10.0, target_id=beaker)
        self.assertAlmostEqual(ledger.lot(beaker).volume_ml, 30.0)
        self.assertIn(stock, ledger.lot(beaker).parent_ids)
        ledger.assert_conserved()

        # Over-capacity fails atomically with zero partial write!
        before_stock = ledger.lot(stock)
        before_beaker = ledger.lot(beaker)
        with self.assertRaises(ValueError):
            ledger.transfer_aliquot(source_id=stock, volume_ml=30.0, target_id=beaker)
        self.assertEqual(ledger.lot(stock).volume_ml, before_stock.volume_ml)
        self.assertEqual(ledger.lot(beaker).volume_ml, before_beaker.volume_ml)
        self.assertEqual(ledger.lot(stock).components_mol, before_stock.components_mol)

        sample = ledger.transfer_aliquot(source_id=beaker, volume_ml=5.0, new_kind="sample")
        waste = ledger.discard_waste(beaker, 5.0)
        prod = ledger.deliver_product(beaker)
        self.assertEqual(ledger.lot(sample).kind, "sample")
        self.assertEqual(ledger.lot(waste).kind, "waste")
        self.assertEqual(ledger.lot(prod).kind, "product")
        ledger.assert_conserved()


class TestRegistryAndDependenciesC04(unittest.TestCase):
    def test_formal_50_and_blocked_sc_tasks(self) -> None:
        ids = load_formal_50_ids()
        self.assertEqual(len(ids), 50)
        self.assertEqual(len(BLOCKED_SC_TASKS), 8)
        self.assertEqual(len(NEEDS_EC_FIX_TASKS), 16)
        for tid in BLOCKED_SC_TASKS:
            self.assertTrue(task_implementation_allowed(tid))
            self.assertFalse(task_implementation_allowed(tid, enforce_sc_block=True))
        self.assertTrue(task_implementation_allowed("circuit"))

    def test_core_has_no_forbidden_imports(self) -> None:
        core_dir = pathlib.Path(__file__).resolve().parents[2] / "src" / "phybench_v2" / "core"
        forbidden = {"isaacsim", "omni", "openai", "anthropic", "google"}
        for py in core_dir.glob("*.py"):
            tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name.split(".")[0], forbidden, f"{py.name} imports {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], forbidden, f"{py.name} imports {node.module}")


if __name__ == "__main__":
    unittest.main()
