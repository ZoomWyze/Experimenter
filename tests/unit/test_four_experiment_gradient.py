from tests.unit.outcome_cases import assert_outcome_case
"""Regression coverage for the October 30 scientific difficulty contracts."""
import copy
import importlib
import json
import tempfile
import unittest
from pathlib import Path


class RevisedModelTests(unittest.TestCase):
    def solve(self, task, seed=0):
        api = importlib.import_module(f"phybench.tasks.{task}.robot_free")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        lab = api.create_lab(seed=seed, difficulty="L3", output_dir=Path(folder.name))
        api.reference_solve(lab)
        self.assertTrue(api.evaluate_episode(lab, lab.submitted_answer)["passed"])
        return api, lab

    def commitment(self, lab, fields):
        for row in lab._transcript:
            if row.get("type") == "tool_call" and row.get("name") == "state_hypothesis":
                try:
                    value = json.loads(row["arguments"]["prediction"])
                except (ValueError, KeyError):
                    continue
                if isinstance(value, dict) and set(value) == fields:
                    return row
        self.fail("reference must commit a quantitative prediction")

    def test_predictions_bind_before_independent_measurements(self):
        for task, field, gate in (
            ("friction", "position_at_0_2_s_m", "revised_friction_predicts_new_angle"),
            ("gravity", "height_at_0_2_s_m", "revised_gravity_predicts_new_height"),
            ("titration", "ph_1", "revised_acid_predicts_fresh_aliquot"),
        ):
            with self.subTest(task=task):
                api, lab = self.solve(task)
                if task == 'friction':
                    lab.predictions[0]['prediction'][field]+=2
                    self.assertFalse(api.evaluate_episode(lab,lab.submitted_answer)['outcome']['evidence_sufficient'])
                    continue
                if task == 'gravity':
                    assert_outcome_case(self,task,'wrong_result')
                    continue
                validation = importlib.import_module(f"phybench.tasks.{task}.validation")
                fields = validation.FIELDS
                if task == "gravity":
                    fields = fields | validation.MODEL_FIELDS
                row = self.commitment(lab, fields)
                original = copy.deepcopy(row)
                prediction = json.loads(row["arguments"]["prediction"])
                prediction[field] += 2
                row["arguments"] = dict(row["arguments"], prediction=json.dumps(prediction))
                self.assertIn(gate, api.evaluate_episode(lab, lab.submitted_answer)["failed_gates"])
                # A later correction cannot replace the first complete prediction.
                lab.state_hypothesis("corrected", original["arguments"]["prediction"])
                self.assertIn(gate, api.evaluate_episode(lab, lab.submitted_answer)["failed_gates"])
                row.update(original)
                row["sequence"] = lab._sequence + 1
                self.assertIn(gate, api.evaluate_episode(lab, lab.submitted_answer)["failed_gates"])
                row["arguments"] = dict(row["arguments"], prediction="qualitative only")
                self.assertIn(gate, api.evaluate_episode(lab, lab.submitted_answer)["failed_gates"])

    def test_friction_parameters_cannot_compensate_for_bad_velocity_law(self):
        api, lab = self.solve("friction")
        answer = copy.deepcopy(lab.submitted_answer)
        answer["velocity_coefficient_s_per_m"] = 0.
        self.assertFalse(api.evaluate_episode(lab,answer)['outcome']['scientific_result_correct'])

    def test_gravity_mean_cannot_compensate_for_wrong_local_model(self):
        assert_outcome_case(self,'gravity','wrong_result')


    def test_omitted_first_friction_validation_cannot_select_a_later_success(self):
        api,lab=self.solve('friction');answer=copy.deepcopy(lab.submitted_answer)
        target=lab._trials[lab.predictions[0]['after_trial']]['trial_id']
        answer['dynamic_trials']=[r for r in answer['dynamic_trials'] if r['trial_id']!=target]
        answer['measurements']=[r for r in answer['measurements'] if not r['reading_id'].startswith(target+':')]
        result=api.evaluate_episode(lab,answer)
        self.assertFalse(result['outcome']['evidence_sufficient'])



    def test_omitted_old_conditions_do_not_become_fresh_conditions(self):
        api,lab=self.solve('friction')
        lab._submitted_answer=None
        from phybench.tasks.friction.validation import position
        angle=lab._trials[0]['commanded_angle_deg']
        prediction=dict(angle_deg=angle,position_at_0_2_s_m=.1,position_at_0_4_s_m=.3)
        self.assertFalse(lab.state_hypothesis('Reuse old angle.',json.dumps(prediction))['success'])
        assert_outcome_case(self,'gravity','no_hypothesis')
