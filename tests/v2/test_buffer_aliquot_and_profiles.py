"""Same-stock aliquot partitioning, remaining volume conservation, and distinct dosing profile tests."""

from __future__ import annotations

import unittest

from phybench_v2.materials.transactions import MaterialLedger
from phybench_v2.tasks.buffer_prep import BufferPrepV2Lab


class TestBufferAliquotAndDistinctProfiles(unittest.TestCase):
    def test_same_stock_partitioned_into_multiple_aliquots_and_waste(self) -> None:
        ledger = MaterialLedger(episode_id="same-stock-test")
        stock = ledger.create_lot(
            kind="stock",
            volume_ml=100.0,
            capacity_ml=100.0,
            components_mol={"acetic_acid": 0.010},
        )
        # Partition the single stock into 3 distinct aliquots + 1 waste pour
        a1 = ledger.transfer_aliquot(source_id=stock, volume_ml=25.0, new_kind="vessel", new_capacity_ml=250.0)
        a2 = ledger.transfer_aliquot(source_id=stock, volume_ml=25.0, new_kind="vessel", new_capacity_ml=250.0)
        a3 = ledger.transfer_aliquot(source_id=stock, volume_ml=10.0, new_kind="sample", new_capacity_ml=50.0)
        w1 = ledger.discard_waste(source_id=stock, volume_ml=15.0)
        ledger.assert_conserved()
        self.assertAlmostEqual(ledger.lot(stock).volume_ml, 25.0, places=9)
        self.assertAlmostEqual(ledger.lot(stock).components_mol["acetic_acid"], 0.0025, places=9)
        self.assertAlmostEqual(ledger.lot(a1).components_mol["acetic_acid"], 0.0025, places=9)
        self.assertAlmostEqual(ledger.lot(a2).components_mol["acetic_acid"], 0.0025, places=9)
        self.assertAlmostEqual(ledger.lot(a3).components_mol["acetic_acid"], 0.0010, places=9)
        self.assertAlmostEqual(ledger.lot(w1).components_mol["acetic_acid"], 0.0015, places=9)
        # Discarded waste cannot be reused
        with self.assertRaises(ValueError):
            ledger.transfer_aliquot(source_id=w1, volume_ml=5.0, new_kind="sample")

    def test_distinct_dosing_profiles_produce_distinct_curves(self) -> None:
        schedules = (
            (1.0, 1.0, 1.0, 1.0),
            (2.0, 2.0, 2.0, 2.0),
            (0.5, 1.5, 3.0, 5.0),
            (4.0, 4.0, 4.0, 4.0),
        )
        curves = set()
        for sched in schedules:
            lab = BufferPrepV2Lab(seed=0, difficulty="L1")
            r0 = lab.prepare_beaker()["result"]
            pts = [r0["ph"]]
            for vol in sched:
                pts.append(lab.add_titrant(vol)["result"]["ph"])
            curves.add(tuple(pts))
        # The four endpoints have different total doses. They are not independent chemistries.
        self.assertEqual(len(curves), len(schedules))


    def test_common_stock_equal_endpoints_and_product_remainder(self):
        # Two paths to each of the same final states. Compare retained material,
        # not just pH curves collected at unrelated total doses.
        for level in ("L1", "L3"):
            lab = BufferPrepV2Lab(seed=0, difficulty=level)
            paths = ((2., 2., 2., 2.), (.5, 1.5, 1., 5.))
            history, endpoints = [], []
            for doses in paths:
                self.assertTrue(lab.prepare_beaker()["success"])
                values = [lab.add_titrant(d)["result"]["ph"] for d in doses]
                cap = lab.measure_capacity()["result"]["capacity_mmol_l_ph"]
                history.append(values)
                endpoints.append((values[-1], cap))
            self.assertNotEqual(history[0][:-1], history[1][:-1])
            self.assertEqual(endpoints[0], endpoints[1])
            before = lab.kernel.snapshot_state()
            first, other = [b["lot_id"] for b in before["beakers"]]
            retained = lab.ledger.lot(other)
            stock = lab.ledger.lot(lab.stock_acid)
            self.assertAlmostEqual(stock.volume_ml, 50.)
            self.assertNotEqual(first, other)
            outcome = lab.submit_and_grade({"beaker_id":0, "observation_review":
                                             {"status":"consistent","readings":[]}})
            self.assertTrue(outcome["valid"])
            product = lab.ledger.lot(lab.kernel.snapshot_state()["delivered_product_id"])
            self.assertAlmostEqual(product.volume_ml, 58.)
            self.assertAlmostEqual(lab.ledger.lot(first).volume_ml, 0.)
            self.assertEqual(lab.ledger.lot(other), retained)
            self.assertEqual(lab.ledger.lot(lab.stock_acid), stock)
            for key, n in retained.components_mol.items():
                self.assertAlmostEqual(product.components_mol[key], n)
            lab.ledger.assert_conserved()


if __name__ == "__main__":
    unittest.main()
