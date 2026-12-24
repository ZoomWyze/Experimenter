"""Counterexample tests for BufferPrepV2Lab capacity, dilution, and aliquot conservation."""

from __future__ import annotations

import unittest

from phybench_v2.tasks.buffer_prep import BufferPrepV2Lab


class TestBufferCapacityCounterexamples(unittest.TestCase):
    def _titrate_to_target_ph(self, lab: BufferPrepV2Lab) -> dict:
        r = lab.prepare_beaker()["result"]
        for _ in range(30):
            if abs(r["ph"] - lab.target_ph) <= 0.03:
                break
            gap = lab.target_ph - r["ph"]
            step = min(2.0, max(0.05, round(round(max(0.05, gap * 2.5) / 0.05) * 0.05, 2)))
            r = lab.add_titrant(step)["result"]
        self.assertLessEqual(abs(r["ph"] - lab.target_ph), 0.03)
        return r

    def test_capacity_measurement_and_dilution_reduce_beta(self) -> None:
        lab = BufferPrepV2Lab(seed=0, difficulty="L1")
        self._titrate_to_target_ph(lab)
        cap_before = lab.measure_capacity()["result"]["capacity_mmol_l_ph"]
        # Adding pure water lowers differential buffer capacity while conserving total moles
        self.assertTrue(lab.add_water(50.0)["success"])
        lab.ledger.assert_conserved()
        cap_after = lab.measure_capacity()["result"]["capacity_mmol_l_ph"]
        self.assertLess(cap_after, cap_before)

    def test_over_dilution_fails_capacity_even_near_target_ph(self) -> None:
        lab = BufferPrepV2Lab(seed=0, difficulty="L1")
        self._titrate_to_target_ph(lab)
        # Excess dilution drives capacity far below target_capacity (6..9 mmol/L/pH)
        self.assertTrue(lab.add_water(180.0)["success"])
        lab.ledger.assert_conserved()
        cap = lab.measure_capacity()["result"]["capacity_mmol_l_ph"]
        self.assertLess(cap, lab.target_capacity - 1.0)
        res = lab.submit_and_grade({"beaker_id": 0, "observation_review": {"status": "consistent", "readings": []}})
        self.assertTrue(res["valid"])
        self.assertFalse(res["passed"])
        self.assertEqual({k for k,v in res["checks"].items() if not v}, {"buffer_capacity"})

    def test_dilution_can_yield_a_deliverable_product(self):
        lab = BufferPrepV2Lab(seed=0, difficulty="L1")
        reading = self._titrate_to_target_ph(lab)
        measured = lab.measure_capacity()["result"]["capacity_mmol_l_ph"]
        target = lab.public_setup()["target_capacity_mmol_l_ph"]
        water = reading["volume_ml"] * (measured / target - 1)
        self.assertTrue(lab.add_water(water)["success"])
        result = lab.submit_and_grade({"beaker_id": 0, "observation_review":
                                       {"status": "consistent", "readings": []}})
        self.assertTrue(result["valid"] and result["passed"])
        self.assertIsNotNone(lab.kernel.snapshot_state()["delivered_product_id"])
        lab.ledger.assert_conserved()

    def test_aliquot_conservation_across_three_beakers_and_rejects_fourth(self) -> None:
        lab = BufferPrepV2Lab(seed=1, difficulty="L1")
        for _ in range(3):
            self.assertTrue(lab.prepare_beaker()["success"])
            lab.ledger.assert_conserved()
        fourth = lab.prepare_beaker()
        self.assertFalse(fourth["success"])
        lab.ledger.assert_conserved()


if __name__ == "__main__":
    unittest.main()
