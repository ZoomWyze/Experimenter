"""Regression checks for the approved fairness fixes, not a real-model evaluation."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from phybench.tasks.titration import robot_free as titration
from phybench.tasks.titration import evaluator as titration_scoring
from phybench.tasks.titration.contract import evidence_requirements
from phybench.tasks.collision_1d import robot_free as collision
from phybench.tasks.collision_1d.design import public_design_requirements
from phybench.tasks.buffer_prep import robot_free as buffer
from phybench.tasks.buffer_prep.contract import PH_NOISE_STD
from phybench.tasks.friction import robot_free as friction






class PublicContractTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.output = Path(self.directory.name)

    def test_titration_rubric_identical_across_tracks_and_levels(self):
        observed = []
        for factory in (titration.create_lab, titration.create_visual_lab):
            for level in ("L1", "L2", "L3"):
                lab = factory(seed=7, output_dir=self.output, difficulty=level)
                observed.append(lab.help()["observation"]["evidence_requirements"])
        self.assertTrue(all(row == evidence_requirements() for row in observed))
        primary = observed[0]["primary_curve"]
        self.assertEqual(primary["window_each_side_ml"], titration_scoring.ENDPOINT_WINDOW_ML)
        self.assertEqual(primary["points_per_equivalence_point"], titration_scoring.ENDPOINT_POINTS)
        self.assertEqual(primary["minimum_past_last_equivalence_point_ml"], titration_scoring.OVERSHOOT_ML)

    def test_collision_rubric_is_complete_and_never_selects_current_level(self):
        observed = []
        for factory in (collision.create_lab, collision.create_visual_lab):
            for level in ("L1", "L2", "L3"):
                lab = factory(seed=7, output_dir=self.output, difficulty=level)
                requirements = lab.help()["observation"]["submission_requirements"]
                self.assertEqual(requirements, public_design_requirements(lab._config))
                self.assertEqual(requirements, lab.public_setup()["submission_requirements"])
                observed.append(requirements)
        self.assertTrue(all(row == observed[0] for row in observed))
        self.assertNotIn("minimum_collision_trials", observed[0])
        base, expanded = observed[0]["design_rubrics"]
        self.assertEqual(base["minimum_collision_conditions"], 6)
        self.assertEqual(base["minimum_repeat_conditions"], 1)
        self.assertEqual(expanded["minimum_collision_trials"], 11)
        self.assertEqual(expanded["minimum_design_cells"], 9)
        for rubric in observed[0]["design_rubrics"]:
            self.assertTrue({"outlier", "difficulty", "active", "anomaly_event_id"}.isdisjoint(rubric))

    def test_collision_public_limits_follow_configuration_not_hardcoded_adapter(self):
        lab = collision.create_lab(seed=0, output_dir=self.output)
        lab._config["levels"]["L1"]["minimum_collision_conditions"] = 8
        self.assertEqual(lab._submission_requirements()["design_rubrics"][0]["minimum_collision_conditions"], 8)

    def test_buffer_instrument_specs_identical_across_tracks_and_levels(self):
        observed = []
        for factory in (buffer.create_lab, buffer.create_visual_lab):
            for level in ("L1", "L2", "L3"):
                lab = factory(seed=7, output_dir=self.output, difficulty=level)
                observed.append(lab.help()["observation"]["ph_instrument"])
        self.assertTrue(all(row == observed[0] for row in observed))
        self.assertEqual(observed[0]["normal_noise_std_ph"], PH_NOISE_STD)
        self.assertFalse(observed[0]["noise_is_hard_bound"])
        # Possible evidence branches are public and identical across levels;
        # the selected hidden event identity must remain private.
        self.assertIn("record_prediction", observed[0]["notes"])
        self.assertNotIn("transient_key", str(observed[0]))

    def test_buffer_correct_display_does_not_override_failed_physical_outcome(self):
        lab = buffer.create_lab(seed=7, output_dir=self.output, difficulty="L1")
        buffer.reference_solve(lab)  # Privileged fixture, not a pixel-reading test.
        with patch.object(lab._model, "ph", return_value=lab.target_ph - 0.059):
            result = buffer.evaluate_episode(lab, lab.submitted_answer)
        self.assertIn("target_reached", result["failed_gates"])
        self.assertFalse(any(g["kind"] == "reading" and not g["passed"] for g in result["hard_gates"]))

    def test_friction_protocol_equal_across_levels_and_uses_track_tool_names(self):
        for factory, tool in ((friction.create_lab, "read_motion_window"), (friction.create_visual_lab, "observe_motion")):
            protocols = [factory(seed=7, output_dir=self.output, difficulty=level).help()["observation"]["operation_protocol"]
                         for level in ("L1", "L2", "L3")]
            self.assertTrue(all(row == protocols[0] for row in protocols))
            self.assertIn(tool, protocols[0]["finish_acquisition"])
            self.assertNotIn("moving", protocols[0])

    def test_friction_recovery_requires_real_acquisition_and_counts_errors(self):
        for factory in (friction.create_lab, friction.create_visual_lab):
            lab = factory(seed=7, output_dir=self.output, difficulty="L1")
            lab.state_hypothesis("Sliding requires exceeding the static threshold", "At 40 degrees the block moves")
            lab.set_mass(100)
            lab.set_angle(40)
            lab.release_block()
            before = len([row for row in lab.transcript if row.get("type") == "tool_call"])
            self.assertFalse(lab.set_angle(35)["success"])
            self.assertEqual(lab._angle_deg, 40)
            self.assertEqual(len([row for row in lab.transcript if row.get("type") == "tool_call"]), before + 1)
            self.assertEqual(len(lab._trials), 0)
            lab.wait_until_stable()
            self.assertFalse(lab.set_mass(200)["success"])
            acquire = lab.observe_motion if getattr(lab, "visual_only", False) else lab.read_motion_window
            self.assertTrue(acquire()["success"])
            self.assertEqual(len(lab._trials), 1)
            self.assertTrue(lab.set_mass(200)["success"])

    def test_friction_settled_stationary_release_needs_no_window(self):
        lab = friction.create_visual_lab(seed=7, output_dir=self.output, difficulty="L1")
        lab.state_hypothesis("A horizontal block stays still", "No displacement")
        lab.set_mass(100)
        lab.set_angle(0)
        lab.release_block()
        lab.wait_until_stable()
        self.assertTrue(lab.set_angle(10)["success"])
        self.assertEqual(len(lab._trials), 0)


if __name__ == "__main__":
    unittest.main()
