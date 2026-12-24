"""Shared manifest and event-chain contract tests."""

import json
import tempfile
import unittest
from pathlib import Path

from phybench.core.run_manifest import write_run_artifacts, verify_run_artifacts


class RunManifestTests(unittest.TestCase):
    def test_terminal_records_bind_level_environment_and_independent_outcomes(self):
        for track in ("numeric-model", "studio-visual"):
            with self.subTest(track=track), tempfile.TemporaryDirectory() as directory:
                result = dict(status="failed", valid=True, passed=False, task_sha256="task",
                              evaluator_sha256="eval", tool_requests=201,
                              outcome=dict(budget_compliant=False, scientific_result_correct=True,
                                           complete_task_success=False))
                args = dict(task_id="gravity", seed=12091, difficulty="L4", track=track,
                            result=result, events=[{"type":"terminal"}],
                            runtime=dict(source_sha256="source", release_manifest_sha256="release",
                                         contract_sha256="request"))
                write_run_artifacts(directory, **args)
                manifest, rows = verify_run_artifacts(directory)
                self.assertEqual(len(rows), 1)
                self.assertTrue(manifest["scientific_result_correct"])
                self.assertFalse(manifest["complete_task_success"])
                self.assertEqual(manifest["failure_class"], "budget_exceeded")
                self.assertEqual(manifest["request_contract_sha256"], "request")
                self.assertEqual(manifest["release_manifest_sha256"], "release")
                with self.assertRaises(FileExistsError):
                    write_run_artifacts(directory, **dict(args, difficulty="L2"))

    def test_robot_free_reference_run_replays_without_model_api(self):
        from tools.evaluation.replay_run import replay
        from tools.evaluation.replay_run import main as replay_main
        from phybench.robot_free.runner import run_episode
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "gravity"
            result = run_episode(task_id="gravity", seed=17, output_dir=output,
                                 difficulty="L1")
            self.assertTrue(result["passed"])
            replayed = replay(output)
            self.assertTrue(replayed["verified"])
            self.assertTrue(replayed["replayed"])
            self.assertEqual(replayed["passed"], result["passed"])
            self.assertEqual(replay_main(["--run-id", "gravity", "--runs-root", directory,
                                          "--verify-only"]), 0)
            result_path = output / "result.json"
            result_path.write_text(result_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "result does not match"):
                replay(output, verify_only=True)

    def test_chain_is_verified_and_immutable(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "episode"
            result = {
                "valid": True, "passed": True, "status": "passed", "evaluator_sha256": "eval",
                "provenance": {
                    "source_sha256": "source", "assets_sha256": "assets",
                    "release_manifest_sha256": "release", "image_digest": "image",
                    "python": "3.12.1", "dependencies": {"numpy": "2.0"},
                    "config_overrides_sha256": {"PHYBENCH_X": "override"},
                },
            }
            events = [{"type": "tool_call", "name": "help", "arguments": {}},
                      {"type": "tool_result", "name": "help", "success": True}]
            manifest = write_run_artifacts(root, task_id="gravity", seed=17, difficulty="L3",
                                           track="robot-free-coding", result=result, events=events)
            loaded, rows = verify_run_artifacts(root)
            self.assertEqual(loaded, manifest)
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[1]["previous_event_hash"], rows[0]["event_hash"])
            self.assertEqual(manifest["request_budget"], 200)
            self.assertEqual(manifest["evaluator_sha256"], "eval")
            expected_environment = {
                "source_sha256": "source", "assets_sha256": "assets",
                "release_manifest_sha256": "release", "image_digest": "image",
                "python": "3.12.1", "dependencies": {"numpy": "2.0"},
                "config_overrides_sha256": {"PHYBENCH_X": "override"},
            }
            from phybench.core.run_manifest import _hash
            self.assertEqual(manifest["environment_fingerprint"], _hash(expected_environment))
            self.assertEqual(write_run_artifacts(root, task_id="gravity", seed=17, difficulty="L3",
                                                 track="robot-free-coding", result=result, events=events),
                             manifest)
            with self.assertRaises(FileExistsError):
                write_run_artifacts(root, task_id="gravity", seed=18, difficulty="L3",
                                    track="robot-free-coding", result=result, events=events)
            rows_path = root / manifest["event_log"]
            altered = json.loads(rows_path.read_text(encoding="utf-8").splitlines()[0])
            altered["payload"]["name"] = "truth"
            rows_path.write_text(json.dumps(altered) + "\n" + rows_path.read_text(encoding="utf-8").splitlines()[1] + "\n",
                                 encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "integrity failure"):
                verify_run_artifacts(root)


if __name__ == "__main__":
    unittest.main()
