from tests.unit.outcome_cases import assert_outcome_case
"""Recover from exploratory guesses without weakening scientific evidence checks."""
import copy
import importlib
import json
import tempfile
import unittest
from pathlib import Path

from phybench.core.predictions import first_prediction
from phybench.robot_free.isolation import dispatch, public_tools
from tools.evaluation.run_numerical_model import numeric_task


class SixExperimentOptimizationTests(unittest.TestCase):
    def lab(self, task, level="L1", visual=False):
        module = importlib.import_module(f"phybench.tasks.{task}.robot_free")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        factory = module.create_visual_lab if visual else module.create_lab
        return module, factory(seed=3, difficulty=level, output_dir=folder.name)

    def prediction(self, lab):
        return json.dumps({key: "none" if key == "fault_type" else 1 for key in lab.prediction_fields})

    def test_outcome_no_hypothesis_exploratory_json_and_malformed_commit_do_not_poison_later_diagnosis(self):
        for task in ('rc_circuit_fault','spectral_mixture_prep'):
            assert_outcome_case(self,task,'no_hypothesis')

    def test_outcome_contract_commitment_is_irreversible_and_reports_no_correctness(self):
        for task in ('rc_circuit_fault','spectral_mixture_prep'):
            assert_outcome_case(self,task,'contract')

    def test_outcome_no_report_exact_json_and_closed_phase_prevent_locking(self):
        for task in ('rc_circuit_fault','spectral_mixture_prep'):
            assert_outcome_case(self,task,'no_report')

    def test_numeric_schema_and_broker_remove_retired_commitment(self):
        for task in ('rc_circuit_fault','spectral_mixture_prep'):
            _,lab=self.lab(task)
            tools=public_tools(lab)
            self.assertEqual(set(tools),{t['name'] for t in numeric_task(task,lab).tools})
            self.assertNotIn('commit_prediction',tools)
            self.assertNotIn('truth',tools)
            self.assertEqual(lab.transcript,[])

    def test_outcome_no_hypothesis_early_valid_commit_locks_without_design_feedback_and_fails_offline(self):
        for task in ('rc_circuit_fault','spectral_mixture_prep'):
            assert_outcome_case(self,task,'no_hypothesis')

    def test_outcome_no_report_omitted_commitment_and_missing_matched_evidence_still_fail(self):
        for task in ('rc_circuit_fault','spectral_mixture_prep'):
            assert_outcome_case(self,task,'no_report')

    def test_outcome_wrong_result_wrong_commitment_gets_no_oracle_but_fails_scientific_gate(self):
        for task in ('rc_circuit_fault','spectral_mixture_prep'):
            assert_outcome_case(self,task,'wrong_result')

    def test_fruit_stages_are_shared_without_assuming_a_fault(self):
        from phybench.tasks.fruit_amino_acid_diagnosis.contract import EVIDENCE_STAGES
        from phybench.tasks.fruit_amino_acid_diagnosis.studio import STUDIO
        contracts = []
        for level in ("L1", "L2", "L3"):
            for visual in (False, True):
                _, lab = self.lab("fruit_amino_acid_diagnosis", level, visual)
                public = lab.help()["observation"]
                contracts.append(public["evidence_stages"])
                self.assertIn("Baseline requires no procedure change", public["goal"])
        self.assertTrue(all(value == contracts[0] for value in contracts))
        for _, description in EVIDENCE_STAGES:
            self.assertIn(description, STUDIO.task_prompt)

    def test_string_paired_profiles_contain_only_displayed_samples(self):
        _, lab = self.lab("string_resonance_identification")
        observation = lab.wait(2.)["observation"]
        table = observation["acquisition_table"]
        for i, x, phase0, phase90 in table["profile_rows"]:
            self.assertAlmostEqual(x, i/24)
            self.assertAlmostEqual(phase0, table["displacement_0_mm"][i])
            self.assertAlmostEqual(phase90, table["displacement_90_mm"][i])
        _, visual = self.lab("string_resonance_identification", visual=True)
        self.assertNotIn("acquisition_table", visual.wait(2.)["observation"])

    def test_titration_correct_transcription_without_endpoint_coverage_is_explained(self):
        module, lab = self.lab("titration")
        lab.state_hypothesis("The acid family is unknown.")
        lab.prepare_sample()
        sample = lab.samples[0]
        readings = [{"sample_id": sample["sample_id"], "burette_reading_ml": sample["initial_reading_ml"],
                     "ph": sample["initial_ph_display"]}]
        from phybench.tasks.titration.evaluator import _readings
        _, gates, details = _readings(lab, {"measurements": readings}, [20.])
        self.assertTrue(all(not g["passed"] for g in gates))
        for instrument in ("burette", "ph"):
            self.assertTrue(details[instrument]["transcription_passed"])
            self.assertEqual(details[instrument]["failure_reasons"], ["endpoint_coverage"])

    def test_calorimetry_wrong_loss_constant_reports_fit_failure(self):
        module, lab = self.lab("calorimetry")
        module.reference_solve(lab)
        answer = copy.deepcopy(lab.submitted_answer)
        answer["heat_loss_per_s"] = .012
        result = module.evaluate_episode(lab, answer)
        self.assertIn("heat_balance_fit", result["failed_gates"])
        self.assertIn("cooling_constant_fits", result["details"]["heat_balance_fit"]["failed_checks"])


if __name__ == "__main__":
    unittest.main()
