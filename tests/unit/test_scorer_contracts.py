"""Behavioral regressions for scorer semantics and immutable episode scoring."""
import copy
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from phybench.studio import catalog as _catalog
from phybench.core import evaluator_freeze as freeze
from phybench.core.execution import atomic_json
from phybench.core.outcomes import OutcomeLabMixin




class EvidenceSemanticsTests(unittest.TestCase):
    def test_display_defect_does_not_change_friction_scientific_diagnosis(self):
        from phybench.tasks.friction.robot_free import create_lab, reference_solve, evaluate_episode
        with tempfile.TemporaryDirectory() as directory:
            lab = create_lab(seed=0, output_dir=directory, difficulty="L1")
            reference_solve(lab)
            answer = copy.deepcopy(lab.submitted_answer)
            self.assertNotIn("anomaly_detected", answer)
            original = evaluate_episode(lab, answer)
            answer["display_defect_detected"] = True
            changed = evaluate_episode(lab, answer)
            self.assertEqual(original["score"], changed["score"])
            self.assertEqual(original["passed"], changed["passed"])
            answer["isolated_anomaly_detected"] = True
            anomaly = evaluate_episode(lab, answer)
            self.assertTrue(changed['outcome']['scientific_result_correct'])
            # Historical alias fields are not part of the current final-result
            # contract. An incorrect required review is the scientific negative.
            self.assertTrue(anomaly['outcome']['scientific_result_correct'])
            self.assertEqual(anomaly["passed"], changed["passed"])
            answer.pop("isolated_anomaly_detected")
            answer["measurement_assessment"] = {
                "anomaly_detected": True,
                "affected_readings": [{"observation": {"reading_id": "invented"}, "quantity": "invented"}],
            }
            incorrect_review = evaluate_episode(lab, answer)
            self.assertFalse(incorrect_review['outcome']['scientific_result_correct'])
            self.assertFalse(incorrect_review["passed"])

    def test_collision_numeric_capture_and_submission_are_independent(self):
        from phybench.tasks.collision_1d.robot_free import create_visual_lab, reference_solve, evaluate_episode
        with tempfile.TemporaryDirectory() as directory:
            lab = create_visual_lab(seed=0, output_dir=directory)
            reference_solve(lab)
            first = evaluate_episode(lab, lab.submitted_answer)
            self.assertTrue(first["passed"])
            self.assertIsNone(first["outcome"]["evidence_sufficient"])
            self.assertEqual(first["outcome"]["evidence_status"], "not_assessed")
            self.assertTrue(first["diagnostics"]["measurement_diagnosis_assessed"])
            lab.on_capture_succeeded("observe", {"view": "photogates"}, {"image_path": "a.png"})
            lab.on_capture_succeeded("observe", {"view": "photogates"}, {"image_path": "a.png"})
            lab._model_frame_ids.add("frame-000001")
            answer = copy.deepcopy(lab.submitted_answer)
            answer["visual_frame_submission"] = ["frame-000001"]
            second = evaluate_episode(lab, answer)
            self.assertEqual(second["outcome"]["scientific_result_correct"], first["outcome"]["scientific_result_correct"])
            self.assertEqual(first["score"], second["score"])
            answer["visual_frame_submission"] = ["invented"]
            frozen = copy.deepcopy(lab.submitted_answer)
            with self.assertRaisesRegex(ValueError, "closed"):
                lab.submit(**answer)
            self.assertEqual(lab.submitted_answer, frozen)


class FreezeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.lab = SimpleNamespace(seed=17, _config={"threshold": .8})

    def test_first_accepted_submission_closes_simple_lab_calls(self):
        class Parent:
            def _call(self, name, arguments):
                return {'success': True}

        class Lab(OutcomeLabMixin, Parent):
            pass

        lab = Lab()
        lab._submitted_answer = {'answer': 42}
        with self.assertRaisesRegex(ValueError, 'closed'):
            lab._call('observe', {})

    def test_snapshot_files_match_manifest_and_identity_changes_with_config(self):
        frozen = freeze.FrozenEvaluator("friction", self.lab, self.root)
        with zipfile.ZipFile(self.root / "evaluator-source.zip") as archive:
            for name, digest in frozen.identity["source_files"].items():
                self.assertEqual(hashlib.sha256(archive.read("phybench/" + name)).hexdigest(), digest)
            self.assertIn("core/array_program.py", frozen.identity["v2_source_files"])
            for name, digest in frozen.identity["v2_source_files"].items():
                self.assertEqual(hashlib.sha256(archive.read("phybench_v2/" + name)).hexdigest(), digest)
        self.assertIn("tasks/friction/model.py", frozen.identity["source_files"])
        self.assertIn("core/scoring.py", frozen.identity["source_files"])
        self.lab._config["threshold"] = .9
        with self.assertRaises(RuntimeError):
            frozen.attach({"valid": True, "passed": True})

    def test_old_results_and_same_seed_new_sessions_cannot_be_overwritten(self):
        old = b'{"seed":17,"score":0.4}'
        (self.root / "result.json").write_bytes(old)
        with self.assertRaises(FileExistsError):
            freeze.FrozenEvaluator("friction", self.lab, self.root)
        self.assertEqual((self.root / "result.json").read_bytes(), old)

    def test_same_session_updates_are_allowed_but_new_owner_is_rejected(self):
        frozen = freeze.FrozenEvaluator("friction", self.lab, self.root)
        result = frozen.attach({"valid": True, "passed": False, "score": .5})
        atomic_json(self.root / "result.json", result)
        result["score"] = .6
        atomic_json(self.root / "result.json", frozen.attach(result))
        with self.assertRaises(FileExistsError):
            freeze.FrozenEvaluator("friction", self.lab, self.root)
        self.assertEqual(json.loads((self.root / "result.json").read_text())["score"], .6)

    def test_atomic_writer_refuses_new_evaluator_or_seed_for_both_results(self):
        old = {"evaluator_sha256": "old", "seed": 17, "score": .4}
        for name in ("result.json", "full_result.json"):
            path = self.root / name
            wrap = lambda value: {"result": value} if name == "full_result.json" else value
            atomic_json(path, wrap(old))
            before = path.read_bytes()
            for changed in ({**old, "evaluator_sha256": "new"}, {**old, "seed": 18}):
                with self.assertRaises(FileExistsError):
                    atomic_json(path, wrap(changed))
                self.assertEqual(path.read_bytes(), before)

    def test_live_source_change_is_rejected_instead_of_relabeled(self):
        frozen = freeze.FrozenEvaluator("friction", self.lab, self.root)
        with patch.object(freeze, "LOADED_MANIFEST", {}):
            with self.assertRaisesRegex(RuntimeError, "restart"):
                frozen.attach({"valid": True, "passed": True})
        with patch.object(freeze, "LOADED_V2_MANIFEST", {}):
            with self.assertRaisesRegex(RuntimeError, "restart"):
                frozen.attach({"valid": True, "passed": True})

    def test_seed_and_manifest_changes_are_rejected(self):
        frozen = freeze.FrozenEvaluator("friction", self.lab, self.root)
        self.lab.seed = 18
        with self.assertRaises(RuntimeError):
            frozen.check()
        self.lab.seed = 17
        path = self.root / "evaluator-freeze.json"
        manifest = json.loads(path.read_text(encoding="utf-8")); manifest["sha256"] = "other"
        path.write_text(json.dumps(manifest), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            frozen.check()

    def test_runner_persists_identity_and_refuses_a_second_run(self):
        from phybench.robot_free.runner import run_episode
        with contextlib.redirect_stdout(io.StringIO()):
            result = run_episode(task_id="friction", seed=17, output_dir=self.root)
        saved = json.loads((self.root / "result.json").read_text(encoding="utf-8"))
        full = json.loads((self.root / "full_result.json").read_text(encoding="utf-8"))
        self.assertEqual(result["evaluator_sha256"], saved["evaluator_sha256"])
        self.assertEqual(saved, full["result"])
        self.assertEqual(saved["seed"], 17)
        from phybench.tasks.friction.evaluator import EVALUATOR_VERSION
        self.assertEqual(saved["evaluator_version"], EVALUATOR_VERSION)
        original = (self.root / "result.json").read_bytes()
        with self.assertRaises(FileExistsError):
            run_episode(task_id="friction", seed=17, output_dir=self.root)
        self.assertEqual((self.root / "result.json").read_bytes(), original)

    def test_status_normalization_has_one_unambiguous_meaning(self):
        cases = [(True, False, "invalid", "failed"), (False, True, "passed", "invalid"),
                 (True, True, "valid_pass", "passed"), (False, False, "failed", "invalid"),
                 (True, True, "infra_error", "infra_error"),
                 (True, True, "configuration_error", "configuration_error"),
                 (True, True, "evaluator_error", "evaluator_error")]
        for valid, passed, status, expected in cases:
            result = freeze.normalize(dict(valid=valid, passed=passed, status=status))
            self.assertEqual(result["status"], expected)
            if not result["valid"]:
                self.assertFalse(result["passed"])


if __name__ == "__main__":
    unittest.main()
