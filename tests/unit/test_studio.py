import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from PIL import Image

from phybench.studio.agent import (
    MAX_NO_TOOL_CALL_CONTINUATIONS,
    NO_TOOL_CALL_CONTINUATION_PROMPT,
    StudioAgent,
)
from phybench.studio.catalog import BENCHMARK_USER_MESSAGE, DECISION_FIELD, TASKS
from phybench.studio.contracts import HELP, StudioTask
from phybench.tasks import BUILTIN_TASKS
from phybench.studio.visual_batches import READ_INSTRUCTIONS, REVIEW_TOOL


class FakeResponsesClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.config = SimpleNamespace(model="gpt-5.6-sol")

    def create(self, input_items, **kwargs):
        self.requests.append({"input": list(input_items), **kwargs})
        if (kwargs.get("instructions") or "").startswith(READ_INSTRUCTIONS):
            ids = [p["text"].split("\n")[0] for item in input_items for p in item.get("content", [])
                   if p.get("type") == "input_text" and p.get("text", "").startswith("frame-")]
            return {"id": "reader", "status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": json.dumps({"frames": [{"frame_id": i,
                 "observation": "unreadable test image", "uncertainty": "test"} for i in ids]})}]}]}
        return self.responses.pop(0)


class StudioTests(unittest.TestCase):
    def test_catalog_exposes_registered_ui_difficulties(self):
        self.assertEqual(set(TASKS), set(BUILTIN_TASKS.ids()))
        for task_id, task in TASKS.items():
            with self.subTest(task=task_id):
                levels = list(BUILTIN_TASKS.get(task_id).metadata["difficulties"])
                self.assertEqual([row["id"] for row in task.public()["difficulties"]], levels)
                self.assertEqual(task.normalize_difficulty(None), task.default_difficulty)
                for level in levels:
                    self.assertEqual(task.normalize_difficulty(level.lower()), level)
                with self.assertRaises(ValueError):
                    task.normalize_difficulty("L5")
        ungraded = StudioTask(task_id="ungraded", title="t", subtitle="s", task_prompt="p", tools=(HELP,))
        self.assertIsNone(ungraded.normalize_difficulty(None))
        with self.assertRaises(ValueError):
            ungraded.normalize_difficulty("L1")

    def test_selected_titration_difficulty_is_not_in_model_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            from phybench.tasks.titration.robot_free import create_visual_lab

            lab = create_visual_lab(seed=0, output_dir=directory, difficulty="L3")
            agent = StudioAgent(
                task=TASKS["titration"],
                lab=lab,
                output_dir=Path(directory),
                emit=lambda kind, payload: None,
                update_scene=lambda name, arguments, result: {"accepted": True},
                client=FakeResponsesClient([]),
            )
            contract = json.dumps(agent.request_contract(), ensure_ascii=False)

        self.assertNotIn("benchmark_difficulty", contract)
        self.assertNotIn('"L3"', contract)
        self.assertEqual(agent.max_rounds, 200)
        self.assertIn('"max_tool_rounds_per_message": 200', contract)

    def test_catalog_maps_every_function_to_task_owned_labs(self):
        # Every registered task, finished or not, has a Studio contract (the scaffold writes one).
        self.assertEqual(set(TASKS), set(BUILTIN_TASKS.ids()))
        for task_id, task in TASKS.items():
            module = __import__(
                f"phybench.tasks.{task_id}.robot_free", fromlist=["create_lab"]
            )
            with tempfile.TemporaryDirectory() as directory:
                factory = getattr(module, "create_visual_lab", module.create_lab)
                lab = factory(seed=0, output_dir=directory)
                for tool in task.tools:
                    parameters = tool["parameters"]
                    self.assertIn(DECISION_FIELD, parameters["properties"])
                    self.assertIn('required', parameters)
                    self.assertTrue(callable(getattr(lab, tool["name"], None)))

    def test_chat_emits_auditable_tool_trajectory_and_updates_scene(self):
        first = {
            "id": "resp_1",
            "model": "gpt-5.6-sol",
            "output": [
                {
                    "type": "reasoning",
                    "summary": [{"type": "summary_text", "text": "先取样，再加滴定剂。"}],
                },
                {
                    "type": "function_call",
                    "call_id": "call_0",
                    "name": "prepare_sample",
                    "arguments": json.dumps({DECISION_FIELD: "取第一份样品。"}),
                },
                {
                    "type": "function_call",
                    "call_id": "call_1",
                    "name": "add_titrant",
                    "arguments": json.dumps(
                        {"volume_ml": 1.0, DECISION_FIELD: "加入第一份滴定剂。"}
                    ),
                },
            ],
        }
        second = {
            "id": "resp_2",
            "model": "gpt-5.6-sol",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "已加入 1.0 mL。"}],
                }
            ],
        }
        events = []
        scenes = []
        with tempfile.TemporaryDirectory() as directory:
            from phybench.tasks.titration.robot_free import create_lab

            lab = create_lab(seed=0, output_dir=directory)
            client = FakeResponsesClient([first, second])
            agent = StudioAgent(
                task=TASKS["titration"],
                lab=lab,
                output_dir=Path(directory),
                emit=lambda kind, payload: events.append((kind, payload)),
                update_scene=lambda name, arguments, result: scenes.append(
                    (name, arguments, result)
                ),
                client=client,
            )
            agent.chat("取样后加入 1.0 mL，然后告诉我结果。")

        event_types = [kind for kind, _ in events]
        self.assertIn("reasoning", event_types)
        self.assertIn("tool_call", event_types)
        self.assertIn("tool_result", event_types)
        self.assertIn("assistant_message", event_types)
        call = next(payload for kind, payload in events if kind == "tool_call" and payload["name"] == "add_titrant")
        self.assertEqual(call["decision_summary"], "加入第一份滴定剂。")
        self.assertEqual(call["arguments"], {"volume_ml": 1.0})
        self.assertEqual([scene[0:2] for scene in scenes], [("prepare_sample", {}), ("add_titrant", {"volume_ml": 1.0})])
        self.assertTrue(all(scene[2]["success"] for scene in scenes))
        self.assertEqual(client.requests[0]["tools"], list(TASKS["titration"].tools) + [REVIEW_TOOL])
        request = next(payload for kind, payload in events if kind == "model_request")
        self.assertEqual(request["new_input_items"][0]["content"][0]["text"], "取样后加入 1.0 mL，然后告诉我结果。")
        response = next(payload for kind, payload in events if kind == "model_response")
        self.assertTrue(any(item["type"] == "function_call" for item in response["output"]))

    def test_studio_budget_includes_review_unknown_and_malformed_calls(self):
        calls = [
            {"type": "function_call", "call_id": "unknown", "name": "missing_tool", "arguments": "{}"},
            {"type": "function_call", "call_id": "malformed", "name": "prepare_sample", "arguments": "{"},
            {"type": "function_call", "call_id": "review", "name": REVIEW_TOOL["name"],
             "arguments": json.dumps({"frame_ids": ["missing-frame"], "question": "Check the reading."})},
        ]
        response = {"id": "resp_invalid_tools", "model": "gpt-5.6-sol", "output": calls}
        continuation = {"id": "resp_continue", "model": "gpt-5.6-sol", "output": [
            {"type": "message", "content": [{"type": "output_text", "text": "Continuing."}]}
        ]}
        with tempfile.TemporaryDirectory() as directory:
            from phybench.tasks.titration.robot_free import create_lab, reference_solve
            from phybench.core.scoring import tool_calls
            from phybench.robot_free.plugins import get_robot_free_plugin

            lab = create_lab(seed=0, output_dir=directory)
            scenes = []
            agent = StudioAgent(
                task=TASKS["titration"], lab=lab, output_dir=Path(directory),
                emit=lambda kind, payload: None,
                update_scene=lambda name, arguments, result: scenes.append(name),
                client=FakeResponsesClient([response, continuation]),
            )
            agent.chat("Continue the experiment.")
            reference_solve(lab)
            recorded_requests = lab._execution_tool_requests
            result = agent._save()
            lab._execution_tool_requests = 200
            at_limit = get_robot_free_plugin("titration").evaluate_episode(lab, lab.submitted_answer)
            lab._execution_tool_requests = 201
            over_limit = get_robot_free_plugin("titration").evaluate_episode(lab, lab.submitted_answer)

        self.assertEqual(agent.tool_requests, 3)
        self.assertEqual(recorded_requests, 3)
        self.assertGreater(len(tool_calls(lab)), agent.tool_requests)
        self.assertEqual(scenes, [])
        self.assertEqual(result["diagnostics"]["tool_requests"], 3)
        self.assertTrue(result["outcome"]["budget_compliant"])
        budget_check = next(row for row in result["outcome"]["checks"] if row["id"] == "request_budget")
        self.assertTrue(budget_check["passed"])
        self.assertTrue(at_limit["outcome"]["budget_compliant"])
        self.assertFalse(over_limit["outcome"]["budget_compliant"])
        self.assertFalse(over_limit["passed"])

    def test_evaluator_errors_are_not_recorded_as_scientific_or_infrastructure_failures(self):
        from phybench.tasks.titration.robot_free import create_lab, reference_solve
        from phybench.core.result_only import EvaluatorConfigurationError
        from phybench.robot_free.plugins import get_robot_free_plugin

        for error, expected_status, expected_class in (
            (EvaluatorConfigurationError("missing scientific check"), "configuration_error", "evaluator_configuration"),
            (RuntimeError("evaluator crashed"), "evaluator_error", "evaluator_execution"),
        ):
            with self.subTest(status=expected_status), tempfile.TemporaryDirectory() as directory:
                lab = create_lab(seed=0, output_dir=directory)
                agent = StudioAgent(
                    task=TASKS["titration"], lab=lab, output_dir=Path(directory),
                    emit=lambda kind, payload: None, update_scene=lambda *_: None,
                    client=FakeResponsesClient([]),
                )
                reference_solve(lab)
                plugin = SimpleNamespace(evaluate_episode=lambda *_: (_ for _ in ()).throw(error))
                with patch("phybench.studio.agent.get_robot_free_plugin", return_value=plugin):
                    result = agent._save()
                self.assertEqual(result["status"], expected_status)
                self.assertFalse(result["valid"])
                self.assertFalse(result["passed"])
                self.assertEqual(result["failure_class"], expected_class)
                self.assertEqual(result["error_type"], type(error).__name__)

    def test_studio_records_the_request_that_exceeds_the_budget(self):
        calls = [
            {"type": "function_call", "call_id": f"call-{index}",
             "name": "missing_tool", "arguments": "{}"}
            for index in range(201)
        ]
        response = {"id": "resp_over_budget", "model": "gpt-5.6-sol", "output": calls}
        with tempfile.TemporaryDirectory() as directory:
            from phybench.tasks.titration.robot_free import create_lab

            lab = create_lab(seed=0, output_dir=directory)
            agent = StudioAgent(
                task=TASKS["titration"], lab=lab, output_dir=Path(directory),
                emit=lambda kind, payload: None,
                update_scene=lambda name, arguments, result: self.fail("invalid tool updated the scene"),
                client=FakeResponsesClient([response]),
                max_consecutive_degenerate_turns=250,
                max_total_degenerate_turns=250,
            )
            agent.chat("Make a sequence of requests.")

        self.assertEqual(agent.tool_requests, 201)
        self.assertEqual(lab._execution_tool_requests, 201)
        budget_check = next(row for row in agent.saved_result["outcome"]["checks"]
                            if row["id"] == "request_budget")
        self.assertFalse(budget_check["passed"])
        self.assertFalse(agent.saved_result["outcome"]["budget_compliant"])

    def test_refraction_studio_contract_is_visual_only(self):
        names = {tool["name"] for tool in TASKS["refraction"].tools}
        self.assertIn("observe", names)
        self.assertNotIn("read_ray_points", names)
        with tempfile.TemporaryDirectory() as directory:
            from phybench.tasks.refraction.robot_free import create_visual_lab

            lab = create_visual_lab(seed=0, output_dir=directory)
            self.assertTrue(lab.emit_laser()["success"])
            result = lab.observe("measurement", "first_ray")
            self.assertTrue(result["success"])
            self.assertTrue(result["observation"]["visual_reading_only"])
            self.assertNotIn("refracted_angle", json.dumps(result))
            self.assertNotIn("_points", json.dumps(result))
            self.assertEqual(lab.measurements, [])
            lab.on_capture_succeeded("observe", {"view": "measurement"}, result["observation"])
            self.assertEqual(lab.measurements, [])
            image = Path(directory)/'frames/measurement.png'
            Image.new('RGB', (32, 32), 'white').save(image)
            observation = dict(result['observation'], image_path=str(image))
            lab.on_capture_prepared('observe', {'view':'measurement'}, observation)
            lab.on_model_images_selected('observe', {'view':'measurement'}, [{'image_path':str(image)}])
            self.assertEqual(lab.measurements, [])
            lab.on_model_inputs_delivered()
            self.assertEqual(lab.measurements[0]['source'], 'delivered_measurement_image')

    def test_isaac_observation_is_attached_as_model_image_input(self):
        first = {
            "id": "resp_visual_1",
            "model": "gpt-5.6-sol",
            "output": [
                {
                    "type": "function_call",
                    "call_id": "call_visual",
                    "name": "observe",
                    "arguments": json.dumps(
                        {"view": "readout", "tag": "baseline", DECISION_FIELD: "查看滴定管、pH 计和烧杯。"}
                    ),
                }
            ],
        }
        second = {
            "id": "resp_visual_2",
            "model": "gpt-5.6-sol",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "已查看仪器。"}],
                }
            ],
        }
        events = []
        with tempfile.TemporaryDirectory() as directory:
            from phybench.tasks.titration.robot_free import create_visual_lab

            # An old-style folder name that carries the level must not reach the model.
            root = Path(directory) / "20261009-120000-titration-l3-gpt-5.6-sol-abcdef"
            frames = root / "frames"
            frames.mkdir(parents=True)
            image = frames / "readout.png"
            Image.new('RGB', (32, 32), 'white').save(image)
            lab = create_visual_lab(seed=0, output_dir=root)
            client = FakeResponsesClient([first, second])

            def capture_scene(name, arguments, result):
                result["observation"].update(
                    {"camera": "readout", "image_path": str(image), "mime_type": "image/png"}
                )
                return {"accepted": True, "observation": result["observation"]}

            agent = StudioAgent(
                task=TASKS["titration"],
                lab=lab,
                output_dir=root,
                emit=lambda kind, payload: events.append((kind, payload)),
                update_scene=capture_scene,
                client=client,
            )
            agent.chat("观察仪器。")

        second_request = client.requests[1]["input"]
        image_parts = [
            part
            for item in second_request
            if item.get("role") == "user"
            for part in item.get("content", [])
            if part.get("type") == "input_image"
        ]
        self.assertEqual(len(image_parts), 1)
        self.assertTrue(image_parts[0]["image_url"].startswith("data:image/png;base64,"))
        outputs = [item["output"] for item in client.requests[2]["input"] if item.get("type") == "function_call_output"]
        self.assertEqual(json.loads(outputs[0])['observation']['image_path'], 'frames/readout.png')
        self.assertNotIn(root.name, json.dumps(client.requests, ensure_ascii=False))
        self.assertIn("model_visual_input", [kind for kind, _ in events])
        requests = [payload for kind, payload in events if kind == "model_request"]
        audited = json.dumps(requests[1], ensure_ascii=False)
        self.assertIn('"type": "input_image"', audited)
        self.assertNotIn("data:image/png;base64", audited)

    def test_gravity_visual_model_never_receives_numeric_trajectory(self):
        first = {
            "id": "resp_gravity_1",
            "model": "gpt-5.6-sol",
            "output": [
                {
                    "type": "function_call",
                    "call_id": "height",
                    "name": "set_drop_height",
                    "arguments": json.dumps({"height_m": 1.2, DECISION_FIELD: "设定释放高度。"}),
                },
                {
                    "type": "function_call",
                    "call_id": "release",
                    "name": "release_apple",
                    "arguments": json.dumps({DECISION_FIELD: "释放苹果。"}),
                },
                {
                    "type": "function_call",
                    "call_id": "trajectory",
                    "name": "read_trajectory",
                    "arguments": json.dumps({"drop_id": 0, DECISION_FIELD: "尝试读取数值轨迹。"}),
                },
                {
                    "type": "function_call",
                    "call_id": "observe",
                    "name": "observe",
                    "arguments": json.dumps(
                        {
                            "view": "measurement",
                            "capture_mode": "sequence",
                            "frame_count": 36,
                            "fps": 30,
                            "tag": "first_drop",
                            DECISION_FIELD: "从序列帧读标尺和秒表。",
                        }
                    ),
                },
            ],
        }
        second = {
            "id": "resp_gravity_2",
            "model": "gpt-5.6-sol",
            "output": [
                {
                    "type": "message",
                    "content": [{"type": "output_text", "text": "已获得下落画面。"}],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            from phybench.tasks.gravity.robot_free import create_visual_lab

            root = Path(directory)
            frames = root / "frames"
            frames.mkdir(parents=True)
            image = frames / "drop.png"
            Image.new('RGB', (32, 32), 'white').save(image)
            lab = create_visual_lab(seed=0, output_dir=root)
            client = FakeResponsesClient([first, second])

            def capture_scene(name, arguments, result):
                # Stands in for the Isaac runtime, which attaches the rendered frames to observe.
                if name != "observe" or not result.get("success"):
                    return {"accepted": True}
                result["observation"].update(
                    {"camera": "measurement", "image_path": str(image), "mime_type": "image/png"}
                )
                return {"accepted": True, "observation": result["observation"]}

            agent = StudioAgent(
                task=TASKS["gravity"],
                lab=lab,
                output_dir=root,
                emit=lambda kind, payload: None,
                update_scene=capture_scene,
                client=client,
            )
            agent.chat("释放一次苹果并观察。")

        outputs = [
            json.loads(item["output"])
            for item in client.requests[2]["input"]
            if item.get("type") == "function_call_output"
        ]
        self.assertEqual(len(outputs), 4)
        # read_trajectory belongs to the CLI track only.
        self.assertFalse(outputs[2]["success"])
        leaked = json.dumps(outputs)
        self.assertNotIn('"t_s"', leaked)
        self.assertNotIn('"height_m": [', leaked)
        image_parts = [
            part
            for item in client.requests[1]["input"]
            if item.get("role") == "user"
            for part in item.get("content", [])
            if part.get("type") == "input_image"
        ]
        self.assertEqual(len(image_parts), 1)

    def test_benchmark_neutral_continuation_resumes_and_bounds_no_tool_calls(self):
        from phybench.tasks.buffer_prep.robot_free import create_lab

        text_only_1 = {
            "id": "resp_text_1",
            "model": "gpt-5.6-sol",
            "output": [{"type": "message", "content": [{"type": "output_text", "text": "Let me check help first."}]}],
        }
        call_help = {
            "id": "resp_help",
            "model": "gpt-5.6-sol",
            "output": [{
                "type": "function_call",
                "call_id": "call_help",
                "name": "help",
                "arguments": json.dumps({DECISION_FIELD: "Read public instructions."}),
            }],
        }
        empty_no_call = {"id": "resp_empty", "model": "gpt-5.6-sol", "output": []}
        text_only_3 = {
            "id": "resp_text_3",
            "model": "gpt-5.6-sol",
            "output": [{"type": "message", "content": [{"type": "output_text", "text": "Still thinking."}]}],
        }

        events = []
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lab = create_lab(seed=73, output_dir=root, difficulty="L1")
            client = FakeResponsesClient([text_only_1, call_help, empty_no_call, text_only_3, empty_no_call])
            agent = StudioAgent(
                task=TASKS["buffer_prep"],
                lab=lab,
                output_dir=root,
                emit=lambda kind, payload: events.append((kind, payload)),
                update_scene=lambda name, arguments, result: {"accepted": True},
                client=client,
                session_mode="benchmark",
            )
            self.assertEqual(
                agent.request_contract()["runtime_boundary"]["max_no_tool_call_continuations"],
                MAX_NO_TOOL_CALL_CONTINUATIONS,
            )
            agent.chat(BENCHMARK_USER_MESSAGE)
            result = json.loads((root / "result.json").read_text(encoding="utf-8"))

        continuations = [payload for kind, payload in events if kind == "no_tool_call_continuation"]
        self.assertEqual(len(continuations), 3)
        self.assertEqual([c["attempt"] for c in continuations], [1, 1, 2])
        self.assertEqual([c["had_assistant_text"] for c in continuations], [True, False, True])
        # Second request received the neutral continuation prompt and resumed tool execution.
        prompt_texts = [
            part["text"]
            for item in client.requests[1]["input"]
            if item.get("role") == "user"
            for part in item.get("content", [])
            if part.get("type") == "input_text"
        ]
        self.assertIn(NO_TOOL_CALL_CONTINUATION_PROMPT, prompt_texts)
        self.assertEqual(len(client.requests), 5)
        self.assertEqual(result["status"], "invalid")
        self.assertEqual(result["termination_reason"], "Model stopped without submitting")
        self.assertEqual(result["no_tool_call_continuations"], MAX_NO_TOOL_CALL_CONTINUATIONS)
        self.assertEqual(result["max_no_tool_call_continuations"], MAX_NO_TOOL_CALL_CONTINUATIONS)


if __name__ == "__main__":
    unittest.main()
