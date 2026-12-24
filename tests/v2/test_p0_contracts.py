"""Offline mechanism, transaction and dispatch tests. No benchmark or model execution."""
from __future__ import annotations
import math
import tempfile
from pathlib import Path
import unittest
from phybench_v2.labs import open_task_lab
from phybench_v2.labs.p0 import REBUILT
from phybench_v2.registry import BLOCKED_SC_TASKS, load_formal_50_ids
from phybench_v2.tasks.rc_diagnosis_v2 import RCDiagnosisV2Lab
from tools.repository.j_kernel_server import run
from tools.repository.j_native_check import controls

CLEAN = {"status": "consistent", "readings": []}


class P0(unittest.TestCase):
    def call(self, ep, name, **kwargs):
        r = ep.dispatch(name, kwargs=kwargs)
        self.assertTrue(r["success"], (ep.task_id, name, r))
        return r.get("result", r)

    def submit(self, ep, **kw):
        self.assertTrue(self.call(ep, "submit", observation_review=CLEAN, **kw)["submitted"])
        self.assertFalse(ep.dispatch("lab_kernel_status")["success"])
        self.assertTrue(ep.kernel.verify_event_chain())
        return ep.host_grade["passed"]

    def test_default_routes(self):
        self.assertEqual(set(REBUILT), set(BLOCKED_SC_TASKS))
        for task in load_formal_50_ids():
            with self.subTest(task=task), open_task_lab(task) as ep, open_task_lab(
                task, visual_only=True
            ) as v:
                self.assertIs(type(ep.underlying), type(v.underlying))
                self.assertEqual(ep.available_tools(), v.available_tools())
                self.assertFalse(ep.dispatch("submit", args=[{}])["success"])
                self.assertFalse(ep.kernel.submitted)
                self.assertFalse(ep.dispatch("physics_truth")["success"])
                if "help" in ep.available_tools()["task_tools"]:
                    self.call(ep, "help")
                self.assertTrue(ep.kernel.verify_event_chain())

    def test_all_levels_keep_the_same_default_contract(self):
        for task in load_formal_50_ids():
            tools = []
            for level in ("L1", "L2", "L3", "L4"):
                with open_task_lab(task, difficulty=level) as ep:
                    tools.append(ep.public_setup()["tools"])
                    self.assertNotIn("difficulty", ep.public_setup())
                    self.assertNotIn("sc_audit_pending", ep.public_setup())
            self.assertEqual(tools, [tools[0]] * 4, task)

    def test_saturation_and_stale_product(self):
        with open_task_lab("spectral_mixture_prep", difficulty="L2") as ep:
            for _ in range(3):
                r = self.call(ep, "take_sample", source="A")
                out = self.call(ep, "measure_absorbance", sample=r["sample"], wavelength_nm=450)
                self.assertEqual(out["readings"][0]["status"], "HIGH")
            self.assertEqual(ep.underlying._anomaly_targets, set())
            self.assertFalse(
                ep.dispatch("transfer_stock", kwargs={"source": "water", "volume_ml": 0.015})["success"]
            )
            self.assertEqual(ep.kernel.snapshot_state()["revision"], 0)

    def test_registered_distillation(self):
        with open_task_lab("batch_distillation_prep") as ep:
            self.assertIn("sample_vapor", ep.available_tools()["task_tools"])
            result = ep.dispatch("submit", kwargs=dict(product_x=0.91, observation_review=CLEAN))
            self.assertFalse(result["success"])
            self.assertFalse(ep.kernel.submitted)
            self.call(ep, "sample_vapor", x_a=0.5)

    def test_kinetics_requires_quantitative_result(self):
        with open_task_lab("conductometric_kinetics") as ep:
            self.assertIn("measure_reaction", ep.available_tools()["task_tools"])
            self.assertIn("measure_standard", ep.available_tools()["task_tools"])
            self.assertFalse(
                ep.dispatch("submit", kwargs={"model_class": "ideal", "observation_review": CLEAN})[
                    "success"
                ]
            )
            self.assertFalse(ep.kernel.submitted)

    def test_repair_routes(self):
        for task, op in [
            ("battery_polarization_diagnosis", "replace_component"),
            ("opamp_distortion_diagnosis", "replace_module"),
            ("gas_seal_diagnosis", "measure_pressure"),
        ]:
            with open_task_lab(task) as ep:
                self.assertIn(op, ep.available_tools()["task_tools"])

    def test_rc_terminal_and_lock(self):
        with open_task_lab("rc_circuit_fault", difficulty="L3") as ep:
            self.assertIsInstance(ep.underlying, RCDiagnosisV2Lab)
            self.assertFalse(self.submit(ep, initial_fault="nonlinear_leakage"))
        with open_task_lab("rc_circuit_fault", difficulty="L3") as ep:
            self.call(ep, "replace_component", part="capacitor")
            self.call(ep, "start_validation")
            self.assertFalse(ep.dispatch("replace_component", kwargs={"part": "contact"})["success"])
            self.assertTrue(self.submit(ep, initial_fault="nonlinear_leakage"))

    def test_server_catalog_and_shared_tools(self):
        job = dict(task="rc_circuit_fault", level="L1", seed=0)
        self.assertEqual(run(job, controls())["profile"], "p0")
        entries = run(
            dict(
                job, actions=[["lab_dc_status", {}], ["lab_op_select_branch", {"branch": "reference"}]]
            ),
            controls(),
        )["history"]
        self.assertEqual(len(entries), 2)

    def test_ammeter_independent_channels(self):
        for seed in range(40):
            with open_task_lab("ammeter_calibration_fault", difficulty="L4", seed=seed) as ep:
                if ep.underlying.fault != "movement_nonlinearity":
                    continue
                for i in range(16):
                    values = self.call(ep, "measure", range_name="low", current_a=0.06)
                    self.assertEqual(len(values["readings"]), 2)
                targets = ep.underlying._anomaly_targets
                self.assertEqual(len(targets), 2)
                self.assertTrue(all(k == "deflection_div" for rid, k in targets))
                self.assertFalse(ep.dispatch("replace_movement")["success"])
                self.call(ep, "disconnect_source")
                self.call(ep, "replace_shunt", range_name="low")
                self.assertEqual(ep.kernel.snapshot_state()["fault"], "movement_nonlinearity")
                self.call(ep, "replace_movement")
                self.assertEqual(ep.kernel.snapshot_state()["fault"], "none")
                return
        self.fail("movement branch missing")

    def test_drag_impulse_and_thermal_relaxation(self):
        with open_task_lab("gravity", difficulty="L3") as ep:
            t = self.call(ep, "release_drop", height_m=2.0)["time_s"]
            self.assertGreater(t, math.sqrt(4.0 / ep.underlying.g))
            self.assertAlmostEqual(ep.underlying._distance(t), 2.0, places=3)
        with open_task_lab("collision_1d", difficulty="L3") as ep:
            for mass in [0.2, 0.5]:
                opts = {"mass_a_kg": mass, "mass_b_kg": 0.3, "velocity_a": 1.0, "velocity_b": 0.0}
                a, b = [self.call(ep, "run_collision", trigger=x, **opts) for x in (True, False)]
                self.assertAlmostEqual(
                    (a["velocity_a"] - b["velocity_a"]) * mass, ep.underlying.impulse, delta=0.001
                )
        with open_task_lab("michelson_refractivity_identification", difficulty="L3") as ep:
            hot, cooling, cold = [
                self.call(ep, "measure_fringes", pressure_kpa=100, hold_s=t)["fringe_count"]
                for t in (0, 4, 60)
            ]
            self.assertLess(hot, cooling)
            self.assertLess(cooling, cold)
            self.assertAlmostEqual(cold, ep.underlying.a, delta=.02)

    def test_electrode_and_venturi(self):
        with open_task_lab("ph_meter_fault", difficulty="L3") as ep:
            curve = [self.call(ep, "measure_ph", solution=x)["ph"] for x in (3, 7, 10, 11, 12)]
            self.assertEqual(curve, sorted(set(curve)))
            self.assertLess(curve[-1] - curve[-2], curve[1] - curve[0])
        with open_task_lab("venturi_meter_fault_diagnosis", difficulty="L3") as ep:
            self.call(ep, "set_flow", flow_l_min=8)
            x = self.call(ep, "wait", seconds=30)
            self.assertLess(x["pressure_pa"], x["reference_pa"])
            self.assertFalse(ep.dispatch("replace_line")["success"])
            self.call(ep, "set_flow", flow_l_min=0)
            self.call(ep, "replace_line")
            self.call(ep, "set_flow", flow_l_min=8)
            x = self.call(ep, "wait", seconds=30)
            self.assertAlmostEqual(x["pressure_pa"], x["reference_pa"], delta=0.2)

    def test_column_transfer_conservation(self):
        with open_task_lab("column_chromatography_prep", difficulty="L3") as ep:
            self.call(ep, "load_column", strength=0.5)
            for _ in range(8):
                row = self.call(ep, "advance_column", volume_ml=1)
                if row["a_mg"] > 2 and row["b_mg"] < 1:
                    self.call(ep, "transfer_fraction", fraction=row["fraction"])
                    self.assertFalse(
                        ep.dispatch("transfer_fraction", kwargs={"fraction": row["fraction"]})[
                            "success"
                        ]
                    )
            self.call(ep, "mix_product")
            a = self.call(ep, "assay_product")
            s = ep.kernel.snapshot_state()
            total = sum(
                map(
                    sum,
                    [
                        s["remaining"],
                        s["product"],
                        *s["samples"],
                        *[v for v in s["fractions"].values() if v],
                    ],
                )
            )
            self.assertAlmostEqual(total, 100.0)
            self.assertTrue(self.submit(ep, batch_revision=a["batch_revision"]))

    def test_spectral_actual_batch(self):
        with open_task_lab("spectral_mixture_prep", difficulty="L3") as ep:
            result = ep.dispatch("submit", kwargs=dict(batch_revision=0, observation_review=CLEAN))
            self.assertFalse(result["success"])
            self.assertFalse(ep.kernel.submitted)
            self.call(ep, "take_sample", source="standard_A")
        with open_task_lab("spectral_mixture_prep", difficulty="L3") as ep:
            engine = ep.underlying
            lots = ep.kernel.snapshot_state()["lots"]
            a, b = engine._concentration(lots["A"])
            c, d = engine._concentration(lots["B"])
            x, y = engine.targets
            amounts = [
                round(100 * (d * x - c * y) / (a * d - b * c), 2),
                round(100 * (a * y - b * x) / (a * d - b * c), 2),
            ]
            for source, volume in zip(["A", "B", "water"], amounts + [100 - sum(amounts)]):
                self.call(ep, "transfer_stock", source=source, volume_ml=volume)
            self.call(ep, "mix_batch")
            result = self.call(ep, "take_sample", source="batch")
            self.call(ep, "measure_absorbance", sample=result["sample"], wavelength_nm=550)
            self.assertFalse(
                ep.dispatch(
                    "measure_absorbance", kwargs={"sample": result["sample"], "wavelength_nm": 550}
                )["success"]
            )
            ep.ledger.assert_conserved()
            self.assertTrue(self.submit(ep, batch_revision=result["batch_revision"]))

    def test_all_pending_pairs_and_visible_localization(self):
        probes = {
            "ammeter_calibration_fault": ("measure", dict(range_name="low", current_a=0.05)),
            "collision_1d": (
                "run_collision",
                dict(mass_a_kg=0.25, mass_b_kg=0.35, velocity_a=0.8, velocity_b=0.0),
            ),
            "column_chromatography_prep": ("run_tlc", dict(strength=0.50)),
            "gravity": ("release_drop", dict(height_m=2.0)),
            "michelson_refractivity_identification": ("measure_fringes", dict(pressure_kpa=50)),
            "ph_meter_fault": ("measure_ph", dict(solution=10.0)),
            "spectral_mixture_prep": ("measure_absorbance", dict(wavelength_nm=550)),
            "venturi_meter_fault_diagnosis": ("wait", dict(seconds=2.0)),
        }
        for task, (op, kw) in probes.items():
            for clean, bad in (("L1", "L2"), ("L3", "L4")):
                with self.subTest(task=task, level=bad), open_task_lab(
                    task, difficulty=clean
                ) as a, open_task_lab(task, difficulty=bad) as b:
                    diffs = set()
                    for _ in range(16):
                        results = []
                        for ep in (a, b):
                            if task == "spectral_mixture_prep":
                                kw["sample"] = self.call(ep, "take_sample", source="standard_A")[
                                    "sample"
                                ]
                            results.append(self.call(ep, op, **kw))
                        x, y = results
                        for row in y["readings"]:
                            q = row["quantity"]
                            if x[q] != y[q]:
                                diffs.add((row["reading_id"], q))
                    self.assertEqual(len(diffs), 2)
                    self.assertEqual(diffs, b.underlying._anomaly_targets)
                    self.assertFalse(a.underlying._anomaly_targets)
                    self.assertEqual(a.kernel.clock_s, b.kernel.clock_s)
                    self.assertEqual(a.kernel.acquisition_index, b.kernel.acquisition_index)

    def test_shared_action_and_broker(self):
        from phybench_v2.core.candidate_runner import _dispatch, _tools

        with open_task_lab("rc_circuit_fault") as ep:
            tools = _tools(ep.candidate_tools())
            out = _dispatch(
                tools,
                {"type": "call", "name": "lab_dc_set_source", "args": [], "kwargs": {"volts": 3.0}},
            )
            self.assertTrue(out["success"])
            self.assertEqual(ep.kernel.snapshot_state()["source_v"], 3.0)
            data = self.call(ep, "wait_and_measure", seconds=1.0)
            replay = self.call(
                ep, "lab_meter_replay", event_id=self.call(ep, "lab_meter_events")["event_ids"][0]
            )
            self.assertEqual(data, replay["record"])
            self.assertEqual(ep.kernel.acquisition_index, 1)
            self.assertFalse(ep.dispatch("replace_component", kwargs={"part": "resistor"})["success"])
            self.assertTrue(ep.kernel.verify_event_chain())

    def test_wrong_review_and_duplicate_submit(self):
        with open_task_lab("gravity", difficulty="L2") as ep:
            for _ in range(3):
                self.call(ep, "release_drop", height_m=2.0)
            self.assertFalse(self.submit(ep, g_m_s2=ep.underlying.g, k_per_s=0.0))
            grade = ep.host_grade
            self.assertFalse(ep.dispatch("submit", kwargs={"observation_review": CLEAN})["success"])
            self.assertIs(ep.host_grade, grade)

    def test_visual_delivery(self):
        with tempfile.TemporaryDirectory() as folder, open_task_lab("gravity", visual_only=True) as ep:
            root = Path(folder)
            (root / (ep.lab_id + ".usdc")).touch()
            out = self.call(ep, "release_drop", height_m=2.0)
            self.assertEqual(set(out), {"capture"})
            paths = [root / "one", root / "two"]
            for path in paths:
                path.write_bytes(b"fixture")
            tag = out["capture"]
            self.assertFalse(ep.tracker.delivered_reading_ids)
            ep.prepare_frame(tag, lambda *_: paths, root)
            self.assertFalse(ep.complete_frame(tag, paths[:1], delivered=True))
            self.assertFalse(ep.tracker.delivered_reading_ids)
            ep.prepare_frame(tag, lambda *_: paths, root)
            self.assertTrue(ep.complete_frame(tag, paths, delivered=True))
            self.assertEqual(len(ep.tracker.delivered_reading_ids), 1)
            self.assertEqual(ep.kernel.acquisition_index, 1)
