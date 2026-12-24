"""Result-only regression tests for the four buffer conditions."""

import tempfile
import unittest

from phybench.tasks.buffer_prep.evaluator import evaluate_episode
from phybench.tasks.buffer_prep.model import BufferModel, PH_TOLERANCE
from phybench.tasks.buffer_prep.robot_free import create_lab, create_visual_lab, reference_solve


LEVELS = ("L1", "L2", "L3", "L4")


class BufferResultOnlyTests(unittest.TestCase):
    def test_scientific_pairing_keeps_l1_l2_and_l3_l4_state_equal(self):
        for seed in range(20):
            l1 = BufferModel(seed=seed, difficulty="L1")
            l2 = BufferModel(seed=seed, difficulty="L2")
            l3 = BufferModel(seed=seed, difficulty="L3")
            l4 = BufferModel(seed=seed, difficulty="L4")
            self.assertEqual(l1.target_ph, l2.target_ph)
            self.assertEqual(l3.target_ph, l4.target_ph)
            self.assertEqual(l1.acid_moles, l2.acid_moles)
            self.assertEqual(l3.acid_moles, l4.acid_moles)
            self.assertEqual(l3.pkas, l4.pkas)

    def test_reference_passes_all_levels_on_both_tracks(self):
        for factory in (create_lab, create_visual_lab):
            for level in LEVELS:
                with self.subTest(track=factory.__name__, level=level), tempfile.TemporaryDirectory() as directory:
                    lab = factory(seed=3, output_dir=directory, difficulty=level)
                    reference_solve(lab)
                    result = evaluate_episode(lab, lab.submitted_answer)
                    self.assertTrue(result["passed"], result)
                    self.assertLessEqual(result["details"]["target_error"], PH_TOLERANCE)
                    self.assertIsNone(result["outcome"]["evidence_sufficient"])
                    self.assertEqual(result["outcome"]["evidence_status"], "not_assessed")

    def test_optional_reports_do_not_gate_a_correct_actual_beaker(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=4, output_dir=directory, difficulty="L4")
            reference_solve(lab)
            answer = dict(lab.submitted_answer, measurements="malformed", reasoning=False,
                          final_ph="not a number", prediction={"wrong": True})
            result = evaluate_episode(lab, answer)
            self.assertTrue(result["passed"], result)
            self.assertIsNone(result["outcome"]["evidence_sufficient"])

    def test_wrong_beaker_identifier_is_invalid(self):
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=1, output_dir=directory)
            lab.prepare_beaker()
            self.assertFalse(evaluate_episode(lab, {"beaker_id": 9})["valid"])


if __name__ == "__main__":
    unittest.main()
