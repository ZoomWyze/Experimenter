import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from phybench.studio.agent import StudioAgent
from phybench.studio.audit import SCHEMA_VERSION, TrajectoryJournal, describe_artifact, read_trajectory
from phybench.studio.catalog import TASKS


class FakeResponsesClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.config = SimpleNamespace(
            model="gpt-5.6-sol",
            reasoning_effort="medium",
            reasoning_summary="auto",
            max_output_tokens=4096,
        )

    def create(self, input_items, **kwargs):
        self.requests.append({"input": list(input_items), **kwargs})
        return self.responses.pop(0)


class StudioAuditTests(unittest.TestCase):
    def test_complete_session_is_persisted_and_replayable(self):
        submit_response = {
            "id": "resp_submit",
            "status": "completed",
            "model": "gpt-5.6-sol",
            "usage": {"input_tokens": 100, "output_tokens": 20},
            "output": [
                {
                    "type": "reasoning",
                    "encrypted_content": "must-not-be-recorded",
                    "summary": [{"type": "summary_text", "text": "证据足够，提交结论。"}],
                },
                {
                    "type": "function_call",
                    "call_id": "call_submit",
                    "name": "submit",
                    "arguments": None,  # populated below from a public fixture
                },
            ],
        }
        final_response = {
            "id": "resp_final",
            "status": "completed",
            "model": "gpt-5.6-sol",
            "output": [
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "最终结论：弱一元酸，约 0.1 mol/L。"}],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            from phybench.tasks.titration.robot_free import create_visual_lab

            root = Path(directory)
            from phybench.tasks.titration.robot_free import reference_solve
            fixture = create_visual_lab(seed=0, difficulty="L2", output_dir=root / "fixture")
            reference_solve(fixture)
            submit_response["output"][1]["arguments"] = json.dumps(fixture._reference_public_submission)
            lab = create_visual_lab(seed=0, difficulty="L2", output_dir=root)
            client = FakeResponsesClient([submit_response, final_response])
            journal = TrajectoryJournal(
                root,
                session_id="audit-test",
                task_id="titration",
                seed=0,
                model=client.config.model,
                benchmark_difficulty="L2",
            )
            sequence = 0

            def emit(kind, payload):
                nonlocal sequence
                sequence += 1
                journal.append({"seq": sequence, "time": time.time(), "type": kind, **payload})

            agent = StudioAgent(
                task=TASKS["titration"],
                lab=lab,
                output_dir=root,
                emit=emit,
                update_scene=lambda name, arguments, result: {"accepted": True},
                client=client,
            )
            emit(
                "session_start",
                {
                    "task": TASKS["titration"].public(),
                    "system_instructions": agent.request_contract()["system_instructions"],
                    "agent_input": agent.request_contract(),
                },
            )
            agent.chat("请完成实验。")

            rows = read_trajectory(root)
            serialized = (root / "trajectory.jsonl").read_text(encoding="utf-8")
            manifest = json.loads((root / "trajectory_manifest.json").read_text(encoding="utf-8"))
            agent_input = json.loads((root / "agent_input.json").read_text(encoding="utf-8"))

            self.assertEqual(rows[0]["schema_version"], SCHEMA_VERSION)
            self.assertEqual(manifest["status"], "complete")
            self.assertEqual(manifest["benchmark_difficulty"], "L2")
            self.assertEqual(manifest["event_count"], len(rows))
            self.assertTrue((root / "replay.html").is_file())
            self.assertEqual(
                {schema["name"] for schema in agent_input["function_schemas"]},
                {tool["name"] for tool in TASKS["titration"].tools} | {"review_visual_frames"},
            )
            self.assertIn("model_request", [row["type"] for row in rows])
            self.assertIn("model_response", [row["type"] for row in rows])
            self.assertIn("reasoning", [row["type"] for row in rows])
            self.assertTrue(
                any(row.get("final") and "最终结论" in row.get("text", "") for row in rows)
            )
            self.assertNotIn("must-not-be-recorded", serialized)
            self.assertNotIn("encrypted_content", serialized)

    def test_visual_artifact_has_portable_path_and_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = root / "frames" / "observation.png"
            frame.parent.mkdir()
            frame.write_bytes(b"png-test-payload")
            journal = TrajectoryJournal(
                root, session_id="image-test", task_id="titration", seed=0, model="fake"
            )
            journal.append(
                {
                    "seq": 1,
                    "time": time.time(),
                    "type": "model_visual_input",
                    "image_path": str(frame),
                    "camera": "readout",
                }
            )
            row = read_trajectory(root)[0]
        self.assertEqual(row["artifacts"][0]["path"], "frames/observation.png")
        self.assertEqual(len(row["artifacts"][0]["sha256"]), 64)

    def test_relative_artifact_paths_resolve_inside_the_run_folder(self):
        # Model-visible tool results carry paths relative to the run folder.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frame = root / "frames" / "observation.png"
            frame.parent.mkdir()
            frame.write_bytes(b"png-test-payload")
            artifact = describe_artifact("frames/observation.png", root)
            self.assertEqual(artifact["path"], "frames/observation.png")
            self.assertIsNone(describe_artifact("../outside.png", root))


if __name__ == "__main__":
    unittest.main()
