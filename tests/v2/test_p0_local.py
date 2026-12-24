"""Offline component regressions, without a benchmark runner or render service."""
from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from phybench_v2.labs import open_task_lab
from phybench_v2.labs.render import station_lines
from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES
from phybench_v2.registry import load_formal_50_ids
from tools.repository.check_p0_mechanisms import audit
from tools.repository.check_p0_operations import PROBES, probe


CLEAN = {"status": "consistent", "readings": []}


class LocalP0(unittest.TestCase):
    def test_public_operations(self):
        self.assertEqual(set(PROBES), set(load_formal_50_ids()))
        for task in PROBES:
            with self.subTest(task=task):
                probe(task, "L4")

    def test_synthetic_holdout(self):
        for task, rows in audit([3]).items():
            with self.subTest(task=task):
                self.assertTrue(all(r["passed"] for r in rows))

    def test_station_coverage(self):
        connected = set()
        for task in PROBES:
            with open_task_lab(task) as ep:
                installed = {st["instrument_id"] for st in ep.full_lab_tool_catalog()["stations"]}
                connected.update((ep.lab_id, st) for st in ep.ports.values())
                self.assertTrue(set(ep.ports.values()) <= installed)
        # Shared scenes contain instruments that are deliberately unused by
        # the formal 50-task set. Verify every registered route and the four
        # stations that were missing from the earlier operation mapping.
        must_be_reachable = {
            ("lab4_chemistry", "balance"),
            ("lab2_optics", "light_source"),
            ("lab3_thermal", "water_bath"),
            ("lab3_thermal", "heater_ctrl"),
        }
        self.assertTrue(must_be_reachable <= connected)

    def test_registered_settings_and_replay_do_not_sample(self):
        with open_task_lab("hall_transport_identification") as ep:
            self.assertTrue(ep.dispatch("lab_op_help")["success"])
            self.assertEqual(ep.kernel.acquisition_index, 0)
            self.assertTrue(ep.dispatch("measure", kwargs={"field_t": 1, "current_ma": 0.5})["success"])
            self.assertEqual(ep.active_station, "probe_array")
            self.assertEqual(ep.kernel.acquisition_index, 1)
            self.assertEqual(len(ep.dispatch("lab_meter_events")["event_ids"]), 1)

    def test_flat_displays_and_repeated_emission(self):
        with open_task_lab("titration") as ep:
            self.assertTrue(ep.dispatch("measure_ph", kwargs={"titrant_ml": 5})["success"])
            self.assertEqual(ep.kernel.acquisition_index, 1)
        with open_task_lab("refraction") as ep:
            self.assertTrue(ep.dispatch("measure_ray", kwargs={"incident_angle_deg": 30})["success"])
            for _ in range(2):
                self.assertTrue(ep.dispatch("lab_meter_replay", kwargs={"event_id": "missing"})["success"] is False)
            self.assertEqual(ep.kernel.acquisition_index, 1)

    def test_invalid_locator_does_not_freeze(self):
        with open_task_lab("gravity") as ep:
            for value in ([], {}, True, None, ""):
                review = {"status": "questioned", "readings": [
                    {"observation": {"reading_id": value}, "quantity": "time_s"}]}
                request = dict(g_m_s2=9.8, k_per_s=0., observation_review=review)
                self.assertFalse(ep.dispatch("submit", kwargs=request)["success"])
                self.assertFalse(ep.kernel.submitted)

    def test_station_route_interlocks_and_budget(self):
        with open_task_lab("rc_circuit_fault") as ep:
            self.assertTrue(ep.dispatch("lab_dc_close_switch")["success"])
            for op in ("lab_op_read_isolated_ohmmeter", "lab_op_select_branch", "lab_op_replace_element"):
                req = dict(station=ep.ports[op], operation=op, parameters={})
                self.assertFalse(ep.dispatch("lab_station_use", kwargs=req)["success"])
            self.assertTrue(ep.dispatch("lab_dc_open_switch")["success"])
            self.assertTrue(ep.dispatch("read_isolated_ohmmeter")["success"])
            self.assertEqual(ep.kernel.tool_step, 6)
            self.assertFalse(ep.dispatch("calculate", kwargs={"program": {}})["success"])
            self.assertEqual(ep.kernel.tool_step, 7)
            self.assertTrue(ep.kernel.verify_event_chain())

    def test_optical_blank_is_shared(self):
        with open_task_lab("spectral_mixture_prep") as ep:
            def measure():
                sample = ep.dispatch("take_sample", kwargs={"source": "standard_A"})["result"]["sample"]
                return ep.dispatch("lab_spectral_measure", kwargs=dict(
                    wavelength_nm=450, sample=sample))["result"]["absorbance"]
            self.assertAlmostEqual(measure(), .6)
            self.assertTrue(ep.dispatch("lab_spectral_blank", kwargs={"raw_blank_value": .02})["success"])
            self.assertAlmostEqual(measure(), .58)
            self.assertFalse(ep.dispatch("set_blank", kwargs={"raw_blank_value": -1})["success"])
            self.assertAlmostEqual(measure(), .58)
            ep.ledger.assert_conserved()

    def test_material_delivery_and_rollback(self):
        with open_task_lab("spectral_mixture_prep") as ep:
            for source, amount in (("A", 20), ("B", 20), ("water", 60)):
                self.assertTrue(ep.dispatch("transfer_stock", kwargs=dict(
                    source=source, volume_ml=amount))["success"])
            revision = ep.dispatch("mix_batch")["result"]["batch_revision"]
            self.assertFalse(ep.dispatch("submit", kwargs=dict(
                batch_revision=revision - 1, observation_review=CLEAN))["success"])
            self.assertFalse(ep.kernel.submitted)
            self.assertFalse(ep.dispatch("submit", kwargs={"batch_revision": revision})["success"])
            state = ep.kernel.snapshot_state()
            batch = state["lots"]["batch"]
            self.assertNotIn("delivered_product_id", state)
            self.assertEqual(ep.ledger.lot(batch).volume_ml, 100)
            self.assertTrue(ep.dispatch("submit", kwargs=dict(
                batch_revision=revision, observation_review=CLEAN))["success"])
            product = ep.ledger.lot(ep.kernel.snapshot_state()["delivered_product_id"])
            self.assertEqual(product.kind, "product")
            self.assertEqual(product.volume_ml, 100)
            self.assertEqual(ep.ledger.lot(batch).volume_ml, 0)
            ep.ledger.assert_conserved()

    def test_missing_product_vs_bad_product(self):
        for task in ("acid_base_liquid_liquid_extraction", "batch_distillation_prep",
                     "enzyme_fractionation_prep", "isopentyl_acetate_prep", "protein_working_solution_prep"):
            with self.subTest(task=task), open_task_lab(task) as ep:
                self.assertFalse(ep.dispatch("submit", kwargs={"observation_review": CLEAN})["success"])
                self.assertFalse(ep.kernel.submitted)
                self.assertIsNone(ep.host_grade)
                self.assertTrue(ep.dispatch("help")["success"])
        with open_task_lab("protein_working_solution_prep") as ep:
            self.assertTrue(ep.dispatch("measure_bradford", kwargs={"concentration": 0.5})["success"])
            result = ep.dispatch("submit", kwargs={"observation_review": CLEAN})
            self.assertFalse(result["success"])
            self.assertFalse(ep.kernel.submitted)

    def test_column_fraction_only_schedule_and_mass(self):
        with open_task_lab("column_chromatography_prep", difficulty="L4") as ep:
            ep.dispatch("load_column", kwargs=dict(strength=.5))
            for _ in range(16):
                row = ep.dispatch("advance_column", kwargs=dict(volume_ml=.5))["result"]
                ep.dispatch("transfer_fraction", kwargs={"fraction": row["fraction"]})
            self.assertEqual(len(ep.underlying._anomaly_targets), 2)
            self.assertTrue(ep.dispatch("mix_product")["success"])
            state = ep.kernel.snapshot_state()
            self.assertTrue(ep.dispatch("submit", kwargs=dict(
                batch_revision=state["revision"], observation_review=CLEAN))["success"])
            self.assertFalse(ep.host_grade["passed"])
            after = ep.kernel.snapshot_state()
            self.assertEqual(after["delivery"]["components_mg"], state["product"])
            self.assertEqual(len(after["delivery"]["fractions"]), 16)
            self.assertEqual(sum(after["product"]), 0)

    def test_visual_reorder_duplicate_retry_and_camera(self):
        with tempfile.TemporaryDirectory() as tmp, open_task_lab("circuit", visual_only=True) as ep:
            root = Path(tmp)
            (root/(ep.lab_id+".usdc")).touch()
            files = [root/"1", root/"2"]
            for p in files:
                p.write_bytes(b"fixture")
            tag = ep.dispatch("lab_dc_close_switch")["result"]["capture"]
            self.assertEqual(ep.tracker.delivered_reading_ids, set())
            def capture(path, pose, frame, key):
                self.assertEqual(tag, key)
                self.assertIn("current_a", frame["_stations"]["analog_ammeter"])
                self.assertIn("voltage_v", frame["_stations"]["analog_voltmeter"])
                return files
            for selection in (files[::-1], files+files, files[:1]):
                ep.prepare_frame(tag, capture, root)
                self.assertFalse(ep.complete_frame(tag, selection, delivered=True))
                self.assertFalse(ep.dispatch("lab_dc_open_switch")["success"])
                self.assertEqual(ep.kernel.acquisition_index, 1)
            ep.prepare_frame(tag, capture, root)
            self.assertTrue(ep.complete_frame(tag, files, delivered=True))
            self.assertEqual(len(ep.tracker.delivered_reading_ids), 2)
            before = ep.kernel.state_digest()
            tag = ep.dispatch("lab_camera_inspect_station", kwargs=dict(
                station="analog_ammeter"))["result"]["capture"]
            ep.prepare_frame(tag, capture, root)
            self.assertTrue(ep.complete_frame(tag, files, delivered=True))
            self.assertEqual(ep.kernel.state_digest(), before)
            self.assertEqual(ep.kernel.acquisition_index, 1)

    def test_public_display_values(self):
        self.assertEqual(station_lines({"readings": [{"quantity": "absorbance", "unit": "AU",
                         "status": "HIGH"}], "absorbance": 1.5}), ["absorbance  HIGH AU"])
        self.assertEqual(station_lines({"readings": [{"instrument": "ocv_v", "unit": "V",
                         "value": 3.1}]}), ["ocv_v  3.1 V"])

    def test_shared_meter_ids_do_not_publish_host_labels(self):
        with open_task_lab("refraction", episode_id="host-secret-L4") as ep:
            row = ep.dispatch("lab_spectral_measure", kwargs={"raw_value": .6})
            self.assertTrue(row["success"])
            self.assertNotIn("host-secret", str(row))
