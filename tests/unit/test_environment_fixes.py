"""Regression cases for the formal-run environment audit fixes."""
import copy
import importlib
import tempfile
import unittest
from pathlib import Path

# Initialize the public registry before importing task plugins individually.
# Studio's package initialization discovers those same plugins.
from phybench.studio import catalog as _studio_catalog


class PublicContractTests(unittest.TestCase):
    def test_requirements_are_disclosed_without_identifying_the_hidden_case(self):
        from phybench.core.observation_review import schema as review_schema
        from phybench.core.public_precision import require_private_precision
        for task in ("refraction", "ammeter_calibration_fault"):
            with self.subTest(task=task), tempfile.TemporaryDirectory() as directory:
                api = importlib.import_module("phybench.tasks." + task + ".robot_free")
                studio = importlib.import_module("phybench.tasks." + task + ".studio")
                labs = [api.create_visual_lab(seed=4, output_dir=directory, difficulty=level)
                        for level in ("L1", "L2", "L3", "L4")]
                setups = [lab.public_setup() for lab in labs]
                self.assertTrue(all(setup == setups[0] for setup in setups))
                submit = next(t for t in studio.STUDIO.tools if t['name'] == 'submit')
                self.assertEqual(submit['parameters']['properties']['observation_review'], review_schema(task))
                self.assertIn('observation_review', submit['parameters']['required'])
                require_private_precision({'prompt': studio.STUDIO.task_prompt,
                                           'tools': studio.STUDIO.tools,
                                           'help': labs[0].help()})

    def test_friction_anomaly_has_same_meaning_in_help_schema_and_prompt(self):
        from phybench.core.observation_review import schema as review_schema
        from phybench.tasks.friction.studio import STUDIO
        submit = next(t for t in STUDIO.tools if t["name"] == "submit")
        self.assertIn('observation_review', submit['description'])
        self.assertEqual(submit['parameters']['properties']['observation_review'], review_schema('friction'))

    def test_titration_public_contract_preserves_private_precision(self):
        from phybench.core.observation_review import schema as review_schema
        from phybench.core.public_precision import require_private_precision
        from phybench.tasks.titration.studio import STUDIO
        submit = next(t for t in STUDIO.tools if t['name'] == 'submit')
        self.assertEqual(submit['parameters']['properties']['observation_review'], review_schema('titration'))
        require_private_precision({'prompt': STUDIO.task_prompt, 'tools': STUDIO.tools})


class CaptureAccountingTests(unittest.TestCase):
    def test_only_successfully_delivered_distinct_images_count(self):
        from phybench.tasks.collision_1d.robot_free import create_visual_lab
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=directory)
            lab.observe("photogates")
            self.assertEqual(lab.evaluation_evidence()["visual_observation_count"], 0)
            for mass in (350, 500):
                self.assertTrue(lab.calibrate_mass(mass)['success'])
            self.assertTrue(lab.configure_collision(350, 500, .5, -.5)['success'])
            self.assertTrue(lab.run_collision()['success'])
            trial = lab._trials[-1]
            lab.on_capture_succeeded("observe", {"view": "overview"}, {"image_path": "overview.png"})
            lab.on_capture_succeeded("observe", {"view": "photogates"}, {})
            self.assertEqual(lab.evaluation_evidence()["visually_observed_trial_ids"], [])
            payload = {"view": "photogates", "image_path": "gate.png"}
            for _ in range(2):
                lab.on_capture_prepared("run_collision", {}, payload)
                lab.on_model_images_selected("run_collision", {}, [payload])
                lab.on_model_inputs_delivered()
            evidence = lab.evaluation_evidence()
            self.assertEqual(evidence["visual_observation_count"], len(trial['events']))
            self.assertEqual(evidence["visually_observed_trial_ids"], [trial['trial_id']])

    def test_scientific_result_does_not_depend_on_optional_receipts(self):
        from phybench.tasks.collision_1d.robot_free import create_visual_lab, reference_solve
        from phybench.tasks.collision_1d.evaluator import evaluate_episode
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=directory)
            reference_solve(lab)
            first = evaluate_episode(lab, lab.submitted_answer)
            self.assertTrue(first["passed"])
            lab._evidence_receipts.clear()
            result = evaluate_episode(lab, lab.submitted_answer)
            self.assertIsNone(result['outcome']['evidence_sufficient'])
            self.assertEqual(first["score"], result["score"])




class UsdReadingGeometryTests(unittest.TestCase):
    def test_thermometer_has_a_single_unrefracted_calibrated_front(self):
        from pxr import Usd
        from phybench.tasks.calorimetry.assets import CalorimetryBench, column_height
        with tempfile.TemporaryDirectory() as directory:
            bench = CalorimetryBench(Usd.Stage.CreateInMemory(), "/World/Lab", texture_dir=directory).build()
            for temperature in (10., 21.7, 28.4, 50.):
                points = bench._column_mesh(temperature).points
                self.assertAlmostEqual(float(points[:, 2].max()), column_height(temperature), places=6)
                self.assertAlmostEqual(float(points[:, 1].max()), -.0042, places=6)
                self.assertAlmostEqual(float(points[:, 1].min()), -.0042, places=6)
            glass = bench.stage.GetPrimAtPath(bench.bench_path + "/Thermometer/Glass")
            self.assertGreaterEqual(min(p[1] for p in glass.GetAttribute("points").Get()), -1e-8)
