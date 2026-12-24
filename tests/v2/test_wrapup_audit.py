"""Offline tests of review boundaries, using synthetic receipts and stubbed physics."""
from __future__ import annotations

import importlib.util
import unittest
from unittest.mock import patch

from phybench_v2.tasks.buffer_prep import BufferPrepV2Lab
from phybench_v2.tasks.hysteresis_memory_identification import HysteresisV2Lab
from phybench_v2.tasks.rc_circuit_fault import RCCircuitFaultV2Lab
from tools.repository import v2_public_analysis as analysis
from tools.repository.run_v2_blind_science import verify_row, verify_pair


def fake_records(task):
    records = []
    for i, (name, args) in enumerate(analysis.plan(task)):
        r = {"reading_id": str(i)}
        if task == analysis.CIRCUIT:
            if name == "set_rheostat":
                load = args[0]
            if name == "close_switch":
                r.update(rheostat_ohm=load, voltage_v=1.0)
        elif task == analysis.BUFFER:
            r.update(volume_ml=50+4*(i//5), ph=4.8)
        elif task == analysis.RC:
            r.update(capacitor_v=1.0)
        else:
            r["series"] = [{"point": j, "field_a_m": 100., "reading_id": f"{i}:{j}", "flux_density_t": 0.25}
                           for j in range(9 if name == "hold_field" else 37)]
        records.append({"action": [name, args], "result": r})
    return records


class TestWrapupAudit(unittest.TestCase):
    def test_policy_and_budget(self):
        for task in analysis.AXES:
            data = fake_records(task)
            self.assertLess(len(data), 100)
            self.assertFalse(analysis.observations(task, data)[0])
            with self.assertRaises(ValueError):
                analysis.observations(task, data[:-1])

    def test_reconstruct_labels_from_paired_displays(self):
        clean = dict(task=analysis.HYST, level="L1", seed=0, public=fake_records(analysis.HYST))
        other = dict(clean, level="L2", public=fake_records(analysis.HYST), host_targets=[])
        other["public"][0]["result"]["series"][7]["flux_density_t"] += .01
        with self.assertRaises(ValueError):
            verify_pair(clean, other)
        other["host_targets"] = [["0:7", "flux_density"]]
        verify_pair(clean, other)

    def test_identifiers_are_copied_only_from_observation(self):
        data = fake_records(analysis.HYST)
        data[4]["result"]["series"][7]["flux_density_t"] += .01
        self.assertEqual(analysis.observations(analysis.HYST, data)[0], [["4:7", "flux_density"]])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional diagnostic requires scipy")
    def test_fit_does_not_use_held_out_observations(self):
        for task in analysis.AXES:
            data = fake_records(task)
            prediction = analysis.analyze(task, data)
            row = dict(task=task, level="L1", public=data, prediction=prediction, host_targets=[])
            verify_row(row)
            if task == analysis.HYST:
                for record in data[1::4]:
                    record["result"]["series"][-1]["flux_density_t"] += .2
            else:
                key = {analysis.BUFFER: "ph", analysis.RC: "capacitor_v",
                       analysis.CIRCUIT: "voltage_v"}[task]
                for record in data[-10 if task != analysis.BUFFER else -5:]:
                    if key in record["result"]:
                        record["result"][key] += .2
            changed = analysis.analyze(task, data)
            self.assertNotEqual(prediction["held_out"], changed["held_out"])
            for name in ("base", "extended"):
                self.assertEqual(prediction["models"][name]["params"], changed["models"][name]["params"])
            with self.assertRaises(ValueError):
                verify_row(row)

    def test_dwell_does_not_shift_sweep(self):
        lab = HysteresisV2Lab(seed=8, difficulty="L2")
        def stub(state, h, dt):
            state["h"] = h
            return h, 0.1
        with patch.object(lab, "_advance", stub), patch(
                "phybench_v2.tasks.hysteresis_memory_identification.sparse_fault_schedule",
                return_value=True) as schedule:
            lab.hold_field(1)
            lab.ramp_field(-1800, 1)
            self.assertFalse(lab._anomaly_targets)
            self.assertFalse(schedule.called)
            lab.ramp_field(1800, 1)
            schedule.assert_called_once_with(8, analysis.HYST, 0)
            self.assertEqual(len(lab._anomaly_targets), 1)
            self.assertEqual(lab.kernel.snapshot_state()["sweep_count"], 1)

    def test_buffer_delivery_needs_capacity_and_volume(self):
        lab = BufferPrepV2Lab(seed=4)
        with patch("phybench_v2.tasks.buffer_prep._solve_ph", return_value=lab.target_ph):
            self.assertTrue(lab.prepare_beaker()["success"])
            self.assertFalse(lab.add_water(201)["success"])
            self.assertTrue(lab.add_water(10)["success"])
            state = lab.kernel.snapshot_state()
            with patch("phybench_v2.tasks.buffer_prep._solve_ph", side_effect=[4.1, 4.2]):
                self.assertTrue(lab.measure_capacity()["success"])
            self.assertEqual(state, lab.kernel.snapshot_state())
            with patch("phybench_v2.tasks.buffer_prep.build_result_only_outcome",
                       side_effect=lambda **kw: kw["primary_checks"]):
                flags = lab.submit_and_grade({"beaker_id": 0, "observation_review":
                                              {"status": "consistent", "readings": []}})
            self.assertTrue(flags["product_ph"] and flags["product_capacity"])
            self.assertFalse(flags["buffer_capacity"])
        lab.ledger.assert_conserved()

    def test_passive_rc_constraint(self):
        lab = RCCircuitFaultV2Lab(seed=0)
        with patch.object(lab, "_integrate", side_effect=AssertionError("must not simulate")):
            result = lab.submit_and_grade(dict(r_ohm=-1, c_f=-1, g_s=0, q_a_v2=0,
                observation_review={"status": "consistent", "readings": []}))
        self.assertTrue(result["valid"])
        self.assertFalse(result["passed"] or result["formal_task_eligible"])
