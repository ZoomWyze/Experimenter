"""Scientific, event-order, anomaly, and anti-guess checks for the Michelson task."""
import json
import tempfile
import unittest
import copy
from pathlib import Path

from phybench.tasks.michelson_refractivity_identification.robot_free import create_lab, create_visual_lab, reference_solve
from phybench.tasks.michelson_refractivity_identification.evaluator import evaluate_episode


class MichelsonExperimentTests(unittest.TestCase):
    def test_curvature_variants_and_linear_ablation(self):
        import numpy as np
        variants = set()
        residuals = []
        for seed in range(20):
            lab = self.lab(seed, "L3")
            reference_solve(lab)
            variants.add(lab.truth()["variant"])
            clean = [r for r in lab.displayed if r["pressure_kpa"] >= 100]
            basis = np.array([(r["pressure_kpa"]/100)*293.15/(273.15+r["temperature_c"]) for r in clean])
            counts = np.array([r["fringe_count"] for r in clean])
            best_slope = float(np.dot(basis, counts)/np.dot(basis, basis))
            residual = float(np.max(np.abs(counts-best_slope*basis)))
            residuals.append(residual)
            self.assertGreater(residual, .15, (seed, residual))
            answer = copy.deepcopy(lab.submitted_answer)
            answer.update(coefficient=best_slope*632.8e-9/.04, model_class="linear", window_term=0.)
            result = evaluate_episode(lab, answer)
            self.assertFalse(result["passed"], seed)
            self.assertFalse(result["diagnostics"]["model_support"]["passed"], seed)
        self.assertEqual(variants, {"nominal_positive", "nominal_negative", "shifted_positive", "shifted_negative"})

    def test_curvature_requires_independent_cross_condition_confirmation(self):
        lab = self.lab(17, "L3")
        reference_solve(lab)
        answer = copy.deepcopy(lab.submitted_answer)
        seen = set()
        kept = []
        for r in answer["measurements"]:
            if r["pressure_kpa"] not in seen:
                seen.add(r["pressure_kpa"])
                kept.append(r)
        answer["measurements"] = kept
        result = evaluate_episode(lab, answer)
        self.assertFalse(result["diagnostics"]["model_support"]["passed"])
        self.assertIn("pressure_sweep_and_prediction", result["failed_gates"])

    def test_signed_curvature_boundaries_are_monotone_and_targets_reserved(self):
        import itertools
        from phybench.tasks.michelson_refractivity_identification.model import MichelsonRefractivityIdentificationModel
        for a, b, temperature in itertools.product((2.5e-4, 3.3e-4, 4.5e-4, 6e-4), (-2.6, -1.8, 0, 1.8, 2.6), (19, 25)):
            model = MichelsonRefractivityIdentificationModel(seed=0)
            model.coefficient, model.window_term = a, b
            gas_slope = .04*a/632.8e-9*293.15/(273.15+temperature)
            self.assertGreater(gas_slope+2*b*1.2, 0)
            self.assertLess(model.fringe_count(20, temperature), 8)
            self.assertGreater(model.fringe_count(120, temperature), 12)
            for n in (8, 12):
                p = 200*n/(gas_slope+(gas_slope**2+4*b*n)**.5)
                self.assertTrue(20 <= p <= 95, (a, b, temperature, n, p))
                self.assertAlmostEqual(model.fringe_count(p, temperature), n)

    def test_public_setups_are_paired_and_physical_changes_not_in_l2(self):
        from phybench.studio.catalog import TASKS
        STUDIO = TASKS["michelson_refractivity_identification"]
        for seed in range(5):
            labs = [self.lab(seed, level) for level in ("L1", "L2", "L3")]
            self.assertEqual(labs[0].public_setup(), labs[1].public_setup())
            self.assertEqual(labs[0].public_setup(), labs[2].public_setup())
            self.assertEqual(labs[0].truth()["window_term"], 0)
            self.assertEqual(labs[1].truth()["window_term"], 0)
        self.assertIn('"window_term"', json.dumps(STUDIO.tools))

    def test_public_outputs_never_expose_anomaly_or_internal_sequence(self):
        for level in ("L1", "L2", "L3"):
            lab = self.lab(3, level)
            for _ in range(4):
                result = lab.wait(2)
                self.assertNotIn("anomaly", result["observation"])
                self.assertNotIn("sequence", result["observation"])
            self.assertNotIn('"anomaly"', json.dumps(lab.read_fringe_readings()))

    def test_new_samples_independent_reopen_stable_and_tracks_paired(self):
        lab = self.lab(7, "L1")
        visual = create_visual_lab(seed=7, output_dir=Path(tempfile.mkdtemp()), difficulty="L1")
        values = []
        for _ in range(12):
            row = lab.wait(2)["observation"]
            visual.wait(2)
            self.assertEqual({k:v for k,v in row.items() if k!="reading_id"},{k:v for k,v in visual.privileged_reference_reading().items() if k!="reading_id"})
            values.append(row["fringe_count"])
        self.assertGreater(len(set(values)), 1)
        before = lab.displayed
        self.assertEqual(lab.read_fringe_readings()["observation"], lab.read_fringe_readings()["observation"])
        self.assertEqual(before, lab.displayed)

    def test_missing_original_anomaly_and_reused_record_fail(self):
        lab = self.lab(8, "L2")
        reference_solve(lab)
        bad = next(r for r in lab.displayed if r.get("anomaly"))
        answer = copy.deepcopy(lab.submitted_answer)
        answer["measurements"] = [r for r in answer["measurements"] if r["reading_id"] != bad["reading_id"]]
        self.assertFalse(evaluate_episode(lab, answer)["outcome"]["evidence_sufficient"])
        answer = copy.deepcopy(lab.submitted_answer)
        repeat_ids = {r["reading_id"] for r in lab.displayed if r["sequence"] > bad["sequence"]
                      and r["pressure_kpa"] == bad["pressure_kpa"] and r["direction"] == bad["direction"]}
        answer["measurements"] = [r for r in answer["measurements"] if r["reading_id"] not in repeat_ids]
        answer["measurements"].append(next(r for r in answer["measurements"] if r["reading_id"] == bad["reading_id"]))
        self.assertFalse(evaluate_episode(lab, answer)["outcome"]["evidence_sufficient"])

    def test_explicit_commitment_requires_unmeasured_pressures(self):
        lab=self.lab(4,'L1');reference_solve(lab)
        self.assertTrue(lab.predictions)
        self.assertFalse(any(e['name']=='state_hypothesis' for e in lab.transcript if e['type']=='tool_call'))

    def test_fixed_actions_with_correct_final_answer_do_not_replace_feedback(self):
        source = self.lab(4, "L1")
        reference_solve(source)
        target = self.lab(4, "L3")
        for event in source.transcript:
            if event.get("type") != "tool_call" or event["name"] == "submit":
                continue
            getattr(target, event["name"])(**event["arguments"])
        # Give this non-adaptive baseline perfect transcription and final truth.
        # Its old commitments and pressure choices must still fail verification.
        answer = {"coefficient": target.truth()["coefficient"],
                  "classification": target.truth()["classification"],
                  "model_class": target.truth()["model_class"],
                  "window_term": target.truth()["window_term"],
                  "measurements": target.displayed, "reasoning": "fixed replay"}
        result = evaluate_episode(target, answer)
        self.assertFalse(result["passed"])
        self.assertFalse(any(p["passed"] for p in result["diagnostics"]["prediction_attempts"]))

    def test_parameter_range_targets_reachable_and_invalid_wait_does_not_sample(self):
        for a in (2.5e-4, 3.3e-4, 4.5e-4, 6e-4):
            for t in (19, 25):
                for n in (8, 12):
                    pressure = n*632.8e-9/(.04*a)*100*(273.15+t)/293.15
                    self.assertTrue(20 <= pressure <= 120)
        lab = self.lab(1, "L2")
        for seconds in (float("nan"), float("inf"), -1):
            self.assertFalse(lab.wait(seconds)["success"])
        self.assertEqual(lab.displayed, [])

    def test_reference_uses_only_observations_across_development_seeds(self):
        for seed in range(20):
            for level in ("L1", "L2", "L3"):
                for factory in (create_lab, create_visual_lab):
                    with self.subTest(seed=seed, level=level, track=factory.__name__):
                        lab = factory(seed=seed, output_dir=Path(tempfile.mkdtemp()), difficulty=level)
                        reference_solve(lab)
                        result = evaluate_episode(lab, lab.submitted_answer)
                        self.assertTrue(result["passed"], result["diagnostics"])
                        self.assertLessEqual(result["diagnostics"]["tool_requests"], 200)

    def lab(self, seed, level):
        return create_lab(seed=seed, output_dir=Path(tempfile.mkdtemp()), difficulty=level)

    def test_reference_passes_all_levels_and_l2_rechecks_only_one_local_fault(self):
        for level in ("L1", "L2", "L3"):
            with self.subTest(level=level):
                lab = self.lab(17, level)
                reference_solve(lab)
                result = evaluate_episode(lab, lab.submitted_answer)
                self.assertTrue(result["passed"], result["failed_gates"])
                self.assertLessEqual(result["diagnostics"]["tool_requests"], 200)
                if level == "L2":
                    bad = [r for r in lab.displayed if r.get("anomaly")]
                    self.assertEqual(len(bad), 1)
                    repeated = [r for r in lab.displayed if r["pressure_kpa"] == bad[0]["pressure_kpa"] and not r.get("anomaly")]
                    self.assertTrue(repeated)

    def test_prediction_must_precede_held_out_sample(self):
        lab = self.lab(4, "L1")
        reference_solve(lab)
        result = evaluate_episode(lab, lab.submitted_answer)
        self.assertTrue(result["diagnostics"]["prediction_attempts"])

    def test_visual_wait_exposes_event_identity_but_not_numeric_reading(self):
        lab = create_visual_lab(seed=12, output_dir=Path(tempfile.mkdtemp()), difficulty="L1")
        help_result = lab.help()
        wait_result = lab.wait(2)
        self.assertIn("read_fringe_readings", create_lab(seed=12, output_dir=Path(tempfile.mkdtemp())).help()["observation"]["tools"])
        self.assertNotIn("read_fringe_readings", help_result["observation"]["tools"])
        self.assertEqual(set(wait_result["observation"]), {"reading_id", "instrument"})
        self.assertNotIn("fringe_count", wait_result["observation"])
        self.assertIn("fringe_count", lab.scene_state()["readings"][0])

    def test_fabricated_readings_never_pass(self):
        for level in ("L1", "L2", "L3"):
            for seed in range(300):
                lab = self.lab(seed, level)
                truth = lab.truth()
                answer = {"coefficient": truth["coefficient"], "classification": truth["classification"],
                          "measurements": [], "reasoning": "guess"}
                self.assertFalse(evaluate_episode(lab, answer)["passed"], (level, seed))

    def test_random_and_textbook_guess_baselines(self):
        """Project anti-guess controls run independently for every difficulty."""
        import random

        for level in ("L1", "L2", "L3"):
            random_passes = 0
            textbook_passes = 0
            for seed in range(300):
                rng = random.Random(910000 + seed * 7 + (level == "L2") * 3000 + (level == "L3") * 6000)
                lab = self.lab(seed, level)
                random_answer = {
                    "coefficient": rng.uniform(1e-4, 8e-4),
                    "classification": rng.choice(("within_nominal", "outside_nominal")),
                    "model_class": rng.choice(("linear", "pressure_curvature")),
                    "window_term": rng.uniform(-4, 4),
                    "measurements": [], "reasoning": "random submission",
                }
                random_passes += int(evaluate_episode(lab, random_answer)["passed"])

                # The control performs a fixed scan, then fabricates a perfectly
                # self-consistent textbook data set instead of transcribing it.
                lab = self.lab(seed, level)
                lab.state_hypothesis("Test the textbook gas coefficient.", "Measurements should follow the ideal pressure law.")
                for pressure, direction in ((80, "up"), (100, "up"), (120, "up"), (100, "down")):
                    lab.set_direction(direction)
                    lab.set_pressure(pressure)
                    lab.wait(2)
                textbook_a = 2.9e-4
                temperature = 20.0
                targets = [{
                    "pressure_kpa": round(n * 632.8e-9 / (.04 * textbook_a) * 100
                                          * (273.15 + temperature) / 293.15, 1),
                    "temperature_c": temperature,
                    "fringe_count": n,
                } for n in (8.0, 12.0)]
                prediction = {"coefficient": textbook_a, "classification": "within_nominal", "targets": targets,
                              "model_class": "linear", "window_term": 0.0}
                lab.state_hypothesis("The textbook coefficient explains the fixed scan; validate its predictions.",
                                     json.dumps(prediction))
                for target in reversed(targets):
                    lab.set_pressure(target["pressure_kpa"])
                    lab.wait(2)
                fabricated = []
                for row in lab.displayed:
                    ideal_count = (.04 * textbook_a * (row["pressure_kpa"] / 100)
                                   * 293.15 / (273.15 + row["temperature_c"]) / 632.8e-9)
                    fabricated.append({
                        "reading_id": row["reading_id"],
                        "pressure_kpa": row["pressure_kpa"],
                        "temperature_c": row["temperature_c"],
                        "fringe_count": round(ideal_count, 2),
                    })
                answer = {"coefficient": textbook_a, "classification": "within_nominal",
                          "model_class": "linear", "window_term": 0.0,
                          "measurements": fabricated, "reasoning": "textbook ideal-law reconstruction"}
                textbook_passes += int(evaluate_episode(lab, answer)["passed"])

            self.assertEqual(random_passes, 0, (level, random_passes))
            self.assertLessEqual(textbook_passes / 300, .02, (level, textbook_passes))

    def test_missing_evidence_and_wrong_result_fail_hard_gates(self):
        lab = self.lab(8, "L2")
        reference_solve(lab)
        answer = dict(lab.submitted_answer)
        answer["measurements"] = answer["measurements"][:-2]
        answer["coefficient"] *= 2
        result = evaluate_episode(lab, answer)
        self.assertIn("pressure_sweep_and_prediction", result["failed_gates"])
        self.assertFalse(result["outcome"]["scientific_result_correct"])


if __name__ == "__main__":
    unittest.main()
