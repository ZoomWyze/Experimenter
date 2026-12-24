"""Full 50/50 native phybench_v2 verification across all 6 shared laboratories."""

from __future__ import annotations

import importlib.util
import unittest

from phybench_v2.labs import ChemistryLab, open_prototype as open_task_lab  # SC8 submit paths use test_sc8_migration.py
from phybench_v2.registry import BLOCKED_SC_TASKS, NATIVE_V2_PROTOTYPE_TASKS, load_formal_50_ids

HAS_NUMPY = importlib.util.find_spec("numpy") is not None


class TestWave4NativeLab4All50(unittest.TestCase):
    def test_all_50_formal_tasks_are_native_v2(self) -> None:
        formal_50 = load_formal_50_ids()
        self.assertEqual(len(formal_50), 50)
        self.assertEqual(set(NATIVE_V2_PROTOTYPE_TASKS), set(formal_50))
        self.assertEqual(len(ChemistryLab.task_ids()), 19)

    def test_pure_python_lab4_pairing_and_submit(self) -> None:
        cases = [
            ("acid_base_liquid_liquid_extraction", "assay_contact", {"ph": 5.0, "volume_ml": 10.0}),
            ("batch_distillation_prep", "sample_vapor", {"x_a": 0.5}),
            ("conductometric_kinetics", "measure_reaction", {"ester_ml": 25.0, "base_ml": 25.0, "temperature_c": 25.0, "seconds": 120.0}),
            ("enzyme_fractionation_prep", "assay_soluble", {"saturation": 0.5, "temperature_c": 4.0}),
            ("enzyme_inhibition_identification", "measure_absorbance", {"substrate_mm": 0.5, "inhibitor_mm": 0.2, "seconds": 300.0}),
            ("fruit_amino_acid_diagnosis", "measure_peak", {"concentration": 0.5, "pigment_conc": 0.1}),
            ("isopentyl_acetate_prep", "sample_gc", {"minutes": 30.0}),
            ("nmr_mixture_identification", "acquire", {"b_value": 0.5}),
            ("protein_working_solution_prep", "measure_bradford", {"concentration": 0.2, "matrix_fraction": 0.1}),
            ("recrystallization_prep", "measure_solubility", {"solvent": "methanol", "temperature_c": 40.0}),
            ("solid_state_spinel_preparation", "calcine_and_measure", {"temperature_c": 1300.0, "hours": 2.0}),
            ("titration", "measure_ph", {"titrant_ml": 10.0}),
        ]
        for tid, op, kwargs in cases:
            with open_task_lab(tid, seed=19, difficulty="L1") as e1, open_task_lab(
                tid, seed=19, difficulty="L2"
            ) as e2, open_task_lab(tid, seed=19, difficulty="L3") as e3, open_task_lab(
                tid, seed=19, difficulty="L4"
            ) as e4:
                self.assertTrue(e1.native_v2)
                self.assertFalse(e1.sc_audit_pending)
                self.assertTrue(e1.g01_human_signed)
                self.assertIsNotNone(e1.ledger)
                self.assertEqual(e1.underlying.physics_truth(), e2.underlying.physics_truth())
                self.assertEqual(e3.underlying.physics_truth(), e4.underlying.physics_truth())
                self.assertNotEqual(e1.underlying.physics_truth(), e3.underlying.physics_truth())
                res = e1.dispatch(op, kwargs=kwargs)
                self.assertTrue(res["success"], f"{tid}.{op} failed: {res}")
                self.assertEqual(e1.kernel.acquisition_index, 1)
                self.assertFalse(e1.dispatch("submit", args=[{}])["success"])
                sub = dict(e1.underlying.physics_truth())
                sub["observation_review"] = {"status": "consistent", "readings": []}
                self.assertTrue(e1.dispatch("submit", args=[sub])["success"])
                outcome = e1.underlying.evaluate_submission()
                self.assertTrue(outcome["valid"])
                self.assertTrue(outcome["passed"])

    @unittest.skipUnless(HAS_NUMPY, "adsorption/assay/isotope/restriction use numpy/scipy")
    def test_numpy_lab4_pairing_and_submit(self) -> None:
        cases = [
            ("competitive_adsorption_identification", "run_breakthrough", {"feed_a": 0.5, "feed_b": 0.5, "flow": 0.05, "duration": 1.0}),
            ("coupled_assay_diagnosis", "run_assay", {"concentration": 0.6, "mode": "reaction", "duration": 60.0}),
            ("isotope_flux_identification", "inject", {"tracer": "100000", "channel": "GAP_full"}),
            ("restriction_map_identification", "run_digest", {"enzymes": "AB"}),
        ]
        for tid, op, kwargs in cases:
            with open_task_lab(tid, seed=21, difficulty="L1") as e1, open_task_lab(
                tid, seed=21, difficulty="L2"
            ) as e2:
                self.assertTrue(e1.native_v2)
                self.assertIsNotNone(e1.ledger)
                self.assertEqual(e1.underlying.physics_truth(), e2.underlying.physics_truth())
                res = e1.dispatch(op, kwargs=kwargs)
                self.assertTrue(res["success"], f"{tid}.{op} failed: {res}")
                sub = dict(e1.underlying.physics_truth())
                sub["observation_review"] = {"status": "consistent", "readings": []}
                self.assertTrue(e1.dispatch("submit", args=[sub])["success"])
                outcome = e1.underlying.evaluate_submission()
                self.assertTrue(outcome["valid"])
                self.assertTrue(outcome["passed"])


if __name__ == "__main__":
    unittest.main()
