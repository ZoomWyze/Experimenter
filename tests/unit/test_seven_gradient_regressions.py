from tests.unit.outcome_cases import assert_outcome_case
"""Scientific counterexamples from the seven-task difficulty audit."""
import copy
import importlib
import json
import tempfile
import unittest
from types import SimpleNamespace

from phybench.core.predictions import first_prediction


class GradientRegressionTests(unittest.TestCase):
    def test_prediction_json_rejects_non_numeric_and_duplicate_fields(self):
        for prediction in ('{"x":"1"}', '{"x":true}', '{"x":NaN}', '{"x":1,"x":2}', '{"x":[]}', '{"x":1e999}'):
            lab = SimpleNamespace(transcript=[
                {"type":"tool_call", "name":"state_hypothesis", "sequence":1, "arguments":{"prediction":prediction}},
                {"type":"tool_result", "name":"state_hypothesis", "sequence":2, "success":True},
            ])
            self.assertEqual(first_prediction(lab, {"x"}), (None, None))

    def reference(self, task, seed=0, level="L3"):
        api = importlib.import_module(f"phybench.tasks.{task}.robot_free")
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        lab = api.create_lab(seed=seed, difficulty=level, output_dir=directory.name)
        api.reference_solve(lab)
        return api, lab

    def test_impulse_cannot_compensate_wrong_restitution(self):
        for seed in range(3):
            api, lab = self.reference("collision_1d", seed)
            answer = dict(lab.submitted_answer, recovery_coefficient=.01)
            self.assertFalse(api.evaluate_episode(lab, answer)["passed"])

    def test_dispersion_cannot_be_fitted_with_zero_b(self):
        api, lab = self.reference("refraction")
        result = api.evaluate_episode(lab, dict(lab.submitted_answer, cauchy_b_um2=1e-9))
        self.assertIn("dispersion_span", result["failed_gates"])

    def test_correct_dispersion_needs_no_fixed_colour_count(self):
        assert_outcome_case(self,'refraction','no_report')

    def test_textbook_heat_without_inferred_cooling_fails(self):
        api, lab = self.reference("calorimetry")
        answer = dict(lab.submitted_answer, delta_h_kj_per_mol=-57., delta_t_k=57/8.36, heat_loss_per_s=.002)
        self.assertIn("heat_balance_fit", api.evaluate_episode(lab, answer)["failed_gates"])

    def test_successful_buffer_does_not_require_hidden_composition_report(self):
        assert_outcome_case(self,'buffer_prep','optional_analysis')

    def test_retrospective_predictions_do_not_count(self):
        cases = (("buffer_prep", "composition_hypothesis_revised"),
                 ("calorimetry", "heat_balance_fit"),
                 ("refraction", "dispersion_prediction_validated"),
                 ("rc_circuit_fault", "diagnosis_before_intervention"),
                 ("spectral_mixture_prep", "recipe_before_transfer"))
        for task, gate in cases:
            with self.subTest(task=task):
                api, lab = self.reference(task)
                self.assertTrue(api.evaluate_episode(lab, lab.submitted_answer)["passed"])
                if task != 'calorimetry':
                    assert_outcome_case(self,task,'no_hypothesis')
                    continue
                calls = [r for r in lab._transcript if r.get("type") == "tool_call" and r.get("name") == getattr(lab, "prediction_tool", "state_hypothesis")]
                prediction = next(r for r in calls if r["arguments"].get("prediction", "").startswith("{"))
                prediction["sequence"] = lab._sequence + 1
                # Move the call/result together; success matching uses transcript order.
                lab._transcript.sort(key=lambda r: r["sequence"])
                self.assertIn(gate, api.evaluate_episode(lab, lab.submitted_answer)["failed_gates"])

    def test_first_complete_prediction_cannot_be_replaced(self):
        api, lab = self.reference("calorimetry")
        call = next(r for r in lab._transcript if r.get("type") == "tool_call" and r.get("name") == "state_hypothesis"
                    and r["arguments"].get("prediction", "").startswith("{"))
        original = copy.deepcopy(call)
        value = json.loads(call["arguments"]["prediction"])
        value["temperature_c"] += 2
        call["arguments"]["prediction"] = json.dumps(value)
        lab._transcript.append(original)
        self.assertIn("heat_balance_fit", api.evaluate_episode(lab, lab.submitted_answer)["failed_gates"])


if __name__ == "__main__":
    unittest.main()
