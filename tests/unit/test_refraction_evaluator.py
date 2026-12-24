from tests.unit.outcome_cases import assert_outcome_case
import json
import math
import tempfile
import unittest

import numpy as np

from phybench.tasks.refraction.evaluator import evaluate_episode
from phybench.tasks.refraction.robot_free import (
    REFRACTION_DIFFICULTIES,
    create_lab,
    create_visual_lab,
    reference_solve,
)

ANTI_GUESS_SEEDS = range(300)






def _reference(factory=create_lab, *, seed=0, level="L1", before=None):
    directory = tempfile.TemporaryDirectory()
    lab = factory(seed=seed, output_dir=directory.name, difficulty=level)
    if before:
        before(lab)
    reference_solve(lab)
    return directory, lab






class RefractionEvaluatorTests(unittest.TestCase):

    def test_outcome_no_report_l2_requires_same_configuration_repeat(self):
        assert_outcome_case(self, 'refraction', 'no_report')

    def test_outcome_no_report_l2_relooking_same_emission_does_not_satisfy_repeat_gate(self):
        assert_outcome_case(self, 'refraction', 'no_report')

    def test_outcome_no_report_l2_repeat_after_new_laser_emission_passes(self):
        assert_outcome_case(self, 'refraction', 'no_report')

    def test_outcome_contract_l2_complete_robust_investigation_passes(self):
        assert_outcome_case(self, 'refraction', 'contract')

    def test_outcome_optional_analysis_l3_rejects_constant_index_classification(self):
        assert_outcome_case(self, 'refraction', 'optional_analysis')

    def test_outcome_corrupt_report_reported_angles_pair_on_wavelength_and_settings(self):
        assert_outcome_case(self, 'refraction', 'corrupt_report')

    def test_outcome_corrupt_report_total_internal_reflection_rows_pair_with_rays_that_did_not_leave(self):
        assert_outcome_case(self, 'refraction', 'corrupt_report')


class RefractionGateTests(unittest.TestCase):
    def test_reference_passes_every_level_on_both_tracks(self):
        for factory in (create_lab, create_visual_lab):
            for level in REFRACTION_DIFFICULTIES:
                for seed in range(20):
                    with self.subTest(track=factory.__name__, level=level, seed=seed):
                        directory, lab = _reference(factory, seed=seed, level=level)
                        with directory:
                            result = evaluate_episode(lab, lab.submitted_answer)
                        self.assertTrue(result["passed"], result["reason"])

    def test_public_setup_is_the_same_at_every_level(self):
        for seed in range(5):
            with tempfile.TemporaryDirectory() as directory:
                setups = {
                    json.dumps(create_lab(seed=seed, output_dir=f"{directory}/{level}", difficulty=level).public_setup())
                    for level in REFRACTION_DIFFICULTIES
                }
            self.assertEqual(len(setups), 1)

    def test_outcome_corrupt_report_angles_off_the_protractor_fail_the_reading_gate(self):
        assert_outcome_case(self, 'refraction', 'corrupt_report')

    def test_outcome_no_report_one_colour_fails_the_evidence_gate(self):
        assert_outcome_case(self, 'refraction', 'no_report')

    def test_outcome_no_hypothesis_changing_the_bench_before_any_hypothesis_fails_the_order_gate(self):
        assert_outcome_case(self, 'refraction', 'no_hypothesis')

    def test_outcome_wrong_result_wrong_index_fails_the_outcome_gate(self):
        assert_outcome_case(self, 'refraction', 'wrong_result')

    def test_outcome_optional_analysis_wrong_anomaly_flag_fails_the_outcome_gate(self):
        assert_outcome_case(self, 'refraction', 'optional_analysis')

    def test_missing_or_incomplete_answers_are_invalid(self):
        directory, lab = _reference(seed=6, level="L3")
        with directory:
            missing = evaluate_episode(lab, None)
            incomplete = evaluate_episode(lab, {**lab.submitted_answer, "cauchy_b_um2": None})
        for result in (missing, incomplete):
            self.assertEqual(result["status"], "invalid")
            self.assertFalse(result["passed"])


class RefractionAntiGuessingTests(unittest.TestCase):
    def test_outcome_contract_l3_constant_model_is_graded_without_optional_dispersion_parameters(self):
        assert_outcome_case(self, 'refraction', 'contract')

    def test_outcome_wrong_result_random_submissions_never_pass(self):
        assert_outcome_case(self, 'refraction', 'wrong_result')

    def test_outcome_corrupt_report_invented_textbook_readings_rarely_pass(self):
        assert_outcome_case(self, 'refraction', 'corrupt_report')


if __name__ == "__main__":
    unittest.main()
