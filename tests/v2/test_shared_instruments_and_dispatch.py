"""Tests for the five reusable shared-lab instruments and unified dispatch()."""

from __future__ import annotations

import importlib.util
import unittest

from phybench_v2.core.observation import DeliveryTracker
from phybench_v2.labs import (
    DCBenchSupply,
    FiniteSlotCounter,
    MaterialPoolTool,
    MeterDisplay,
    SpectralDetector,
    open_task_lab,
)
from phybench_v2.materials.transactions import MaterialLedger

HAS_NUMPY = importlib.util.find_spec("numpy") is not None


class TestSharedInstruments(unittest.TestCase):
    def test_dc_bench_interlock_and_bounds(self) -> None:
        dc = DCBenchSupply(load_low_ohm=2.0, load_high_ohm=20.0, voltage_low_v=0.0, voltage_high_v=5.0)
        self.assertTrue(dc.set_source(3.0)["source_v"] == 3.0)
        self.assertTrue(dc.set_load(10.0)["load_ohm"] == 10.0)
        dc.close_switch()
        with self.assertRaises(ValueError):
            dc.service_interlock()
        dc.open_switch()
        self.assertEqual(dc.service_interlock()["service_count"], 1)
        with self.assertRaises(ValueError):
            dc.set_load(0.5)

    def test_meter_display_quantization_and_idempotent_replay(self) -> None:
        tracker = DeliveryTracker()
        meter = MeterDisplay(episode_id="ep1", tracker=tracker)
        r = meter.emit(
            quantity="voltage_v",
            true_value=1.500,
            unit="V",
            step=0.01,
            low=0.0,
            high=3.0,
            view="voltmeter",
            offset=0.20,
            acquisition_index=0,
        )
        self.assertTrue(r["visible_change"])
        replayed = meter.replay(r["event_id"])
        self.assertTrue(replayed["replayed"])
        self.assertEqual(replayed["value"], r["value"])
        self.assertEqual(meter.event_ids(), [r["event_id"]])

    def test_spectral_detector_blank_and_saturation_guard(self) -> None:
        tracker = DeliveryTracker()
        meter = MeterDisplay(episode_id="ep2", tracker=tracker)
        spec = SpectralDetector(meter=meter, low=0.0, high=1.5, step=0.001)
        spec.calibrate_blank(0.05)
        r_ok = spec.measure(raw_value=0.55)
        self.assertAlmostEqual(r_ok["value"], 0.50, places=3)
        self.assertFalse(r_ok["saturated"])
        r_sat = spec.measure(raw_value=1.80, offset=0.20)
        self.assertTrue(r_sat["saturated"])
        self.assertFalse(r_sat["visible_change"])

    def test_material_pool_tool_conservation_and_atomic_rollback(self) -> None:
        ledger = MaterialLedger(episode_id="ep3")
        pool = MaterialPoolTool(ledger)
        stock = pool.create_stock(volume_ml=50.0, components_mol={"acid": 0.01})["lot_id"]
        out = pool.transfer(source_lot=stock, volume_ml=10.0)
        self.assertAlmostEqual(out["source_remaining_ml"], 40.0)
        self.assertAlmostEqual(out["target_volume_ml"], 10.0)
        with self.assertRaises(ValueError):
            pool.transfer(source_lot=stock, volume_ml=99.0)
        self.assertAlmostEqual(ledger.lot(stock).volume_ml, 40.0)
        self.assertEqual(pool.balance_summary()["lot_count"], 2)

    def test_finite_slot_counter_atomic(self) -> None:
        slots = FiniteSlotCounter(name="columns", capacity=3)
        self.assertEqual(slots.consume(2)["remaining"], 1)
        with self.assertRaises(ValueError):
            slots.consume(2)
        self.assertEqual(slots.status()["used"], 2)


class TestSharedLabDispatch(unittest.TestCase):
    def test_native_circuit_dispatch_and_forbidden_oracle(self) -> None:
        with open_task_lab("circuit", seed=3, difficulty="L1") as ep:
            tools = ep.available_tools()
            self.assertIn("lab_dc_service", tools["lab_tools"])
            self.assertIn("set_rheostat", tools["task_tools"])
            self.assertNotIn("physics_truth", tools["task_tools"])
            self.assertNotIn("_model", tools["task_tools"])

            self.assertFalse(ep.dispatch("physics_truth")["success"])
            self.assertFalse(ep.dispatch("_model")["success"])
            self.assertFalse(ep.dispatch("nonexistent_tool")["success"])

            self.assertTrue(ep.dispatch("lab_dc_set_source", kwargs={"volts": 2.5})["success"])
            self.assertEqual(ep.kernel.acquisition_index, 0)
            loaded = ep.dispatch("lab_dc_close_switch")["result"]
            self.assertTrue(ep.kernel.snapshot_state()["closed"])
            self.assertGreater(loaded["current_a"], 0)
            self.assertFalse(ep.dispatch("lab_dc_service")["success"])
            unloaded = ep.dispatch("lab_dc_open_switch")["result"]
            self.assertFalse(ep.kernel.snapshot_state()["closed"])
            self.assertEqual(unloaded["current_a"], 0)
            self.assertGreater(unloaded["voltage_v"], loaded["voltage_v"])
            for row in (loaded, unloaded):
                replay = ep.dispatch("lab_meter_replay", kwargs={"event_id": row["event_id"]})
                self.assertEqual(replay["record"], row)
            self.assertTrue(ep.dispatch("lab_dc_service")["success"])

            self.assertTrue(ep.dispatch("set_rheostat", args=[10.0])["success"])
            status = ep.dispatch("lab_kernel_status")
            self.assertTrue(status["success"])
            self.assertEqual(status["acquisition_index"], 2)

    @unittest.skipUnless(HAS_NUMPY, "bridged canonical plugins require numpy")
    def test_bridged_optics_and_chemistry_dispatch(self) -> None:
        with open_task_lab("refraction", seed=0, difficulty="L1") as ep:
            self.assertIn("lab_spectral_measure", ep.lab_tools())
            self.assertTrue(ep.dispatch("lab_spectral_blank", kwargs={"raw_blank_value": 0.02})["success"])
            m = ep.dispatch("lab_spectral_measure", kwargs={"raw_value": 0.42})
            self.assertTrue(m["success"])
            self.assertAlmostEqual(m["value"], 0.40, places=3)
            self.assertTrue(ep.dispatch("lab_meter_replay", kwargs={"event_id": m["event_id"]})["replayed"])
            self.assertFalse(ep.dispatch("truth")["success"])

        with open_task_lab("conductometric_kinetics", seed=0, difficulty="L1") as ep:
            self.assertIn("lab_material_transfer", ep.lab_tools())
            self.assertIn("lab_slot_consume", ep.lab_tools())
            stock = ep.dispatch("lab_material_create_stock", kwargs={"volume_ml": 25.0})
            self.assertTrue(stock["success"])
            self.assertTrue(ep.dispatch("lab_slot_consume", kwargs={"count": 1})["success"])
            self.assertEqual(ep.dispatch("lab_slot_status")["remaining"], 23)


if __name__ == "__main__":
    unittest.main()
