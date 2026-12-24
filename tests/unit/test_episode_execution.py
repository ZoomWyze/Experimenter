"""Failure injection and concurrent-session regressions for episode execution."""
import ast
import json
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from phybench.core.execution import InfrastructureError, missing_artifacts
from phybench.core.task_selection import enabled_task_ids
with patch.dict(os.environ, {"PHYBENCH_STUDIO_ACCESS_TOKEN": "test-token-" + "x" * 32}):
    from phybench.studio import server
from phybench.studio.agent import StudioAgent
from phybench.studio.catalog import TASKS
from phybench.studio.scene_lease import SceneLease
from phybench.robot_free.plugins import get_robot_free_plugin


def call(name, arguments=None):
    return {"type": "function_call", "name": name, "call_id": name,
            "arguments": json.dumps(arguments or {})}


def circuit_submission():
    return {"response_model": {"constants": {"E": 1.5, "r": 1.0},
            "steps": [{"name": "I", "expression": "E/(r+resistance_ohm)"}],
            "outputs": {"current_a": "I", "voltage_v": "E-r*I", "emf_v": "E", "internal_resistance_ohm": "r"}},
            "observation_review": {"status": "consistent", "readings": []}}


class Client:
    config = SimpleNamespace(model="test-model")

    def __init__(self, outputs):
        self.outputs = iter(outputs)

    def create(self, *args, **kwargs):
        value = next(self.outputs)
        if isinstance(value, Exception):
            raise value
        return {"output": value}


class EpisodeExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.events = []

    def agent(self, outputs, update_scene=lambda *args: None):
        lab = get_robot_free_plugin("circuit").create_visual_lab(seed=0, output_dir=self.root, difficulty="L1")
        return StudioAgent(task=TASKS["circuit"], lab=lab, output_dir=self.root,
                           client=Client(outputs), session_mode="benchmark", update_scene=update_scene,
                           emit=lambda kind, value: self.events.append((kind, value)))

    def result(self):
        result = json.loads((self.root / "result.json").read_text(encoding="utf-8"))
        full = json.loads((self.root / "full_result.json").read_text(encoding="utf-8"))
        self.assertEqual(full["result"], result)
        self.assertEqual(missing_artifacts(self.root, ("result.json", "full_result.json", "transcript.jsonl", "dashboard.html")), [])
        self.assertFalse(list(self.root.glob("*.tmp")))
        return result

    def test_no_submission_has_terminal_result_and_cannot_continue(self):
        agent = self.agent([[], [], []])
        agent.chat("")
        result = self.result()
        self.assertFalse(result["passed"])
        self.assertEqual(result["status"], "invalid")
        with self.assertRaises(RuntimeError):
            agent.chat("")

    def test_api_and_capture_failures_are_infrastructure_errors(self):
        for capture in (False, True):
            with self.subTest(capture=capture):
                self.root = Path(self.temp.name) / str(capture)
                def broken(*args):
                    raise InfrastructureError("capture failed")
                agent = self.agent([[call("help")]] if capture else [TimeoutError("provider")], broken)
                with self.assertRaises(Exception):
                    agent.chat("")
                self.assertEqual(self.result()["status"], "infra_error")

    def test_multi_call_output_cannot_exceed_episode_budget(self):
        agent = self.agent([[call("help") for _ in range(200)] + [call("submit")]])
        agent.chat("")
        result = self.result()
        self.assertEqual(result["tool_requests"], 199)
        self.assertIn("reserved", result["termination_reason"])
        self.assertIsNone(agent.lab.submitted_answer)

    def test_round_exhaustion_is_not_infrastructure_failure(self):
        agent = self.agent([[]])
        agent.max_rounds = 1
        agent.chat("")
        self.assertEqual(self.result()["status"], "invalid")
        self.assertEqual(agent.terminal_status, "invalid")
        statuses = [payload["episode_status"] for kind, payload in self.events
                    if kind == "status" and "episode_status" in payload]
        self.assertEqual(statuses[-1], self.result()["status"])

    def test_last_round_offers_only_submit_after_tool_result(self):
        agent = self.agent([[call("help")], [call("submit", circuit_submission())], []])
        agent.max_rounds = 2
        agent.chat("")
        requests = [payload for kind, payload in self.events if kind == "model_request"]
        final = next(row for row in requests if row.get("phase") == "final_submission")
        self.assertEqual(final["tool_names"], ["submit"])
        self.assertTrue(any(kind == "tool_result" and payload["name"] == "help" for kind, payload in self.events))
        self.assertTrue(self.result()["valid"])

    def test_last_tool_request_offers_submission_before_round_limit(self):
        agent = self.agent([[call("submit", circuit_submission())], []])
        agent.tool_requests = 199
        agent.lab._execution_tool_requests = 199
        agent.chat("")
        final = next(payload for kind, payload in self.events
                     if kind == "model_request" and payload.get("phase") == "final_submission")
        self.assertEqual(final["tool_names"], ["submit"])
        self.assertEqual(self.result()["tool_requests"], 200)
        self.assertTrue(self.result()["valid"])

    def test_incomplete_partial_tool_call_is_never_executed(self):
        agent = self.agent([])
        partial = {"status": "incomplete", "incomplete_details": {"reason": "max_output_tokens"},
                   "output": [call("help")]}
        responses = iter([partial, {"status": "completed", "output": []}, {"status": "completed", "output": []}])
        agent._request_model = lambda **kwargs: next(responses)
        agent.chat("")
        self.assertFalse(any(kind == "tool_call" for kind, _ in self.events))
        self.assertFalse(any(item.get("type") == "function_call" for item in agent.history))
        audit = next(payload for kind, payload in self.events if kind == "model_response")
        self.assertEqual(audit["incomplete_details"], {"reason": "max_output_tokens"})
        self.assertEqual(self.result()["status"], "invalid")

    def test_summary_failure_preserves_exact_saved_scientific_result(self):
        submission = call("submit", circuit_submission())
        agent = self.agent([[submission], TimeoutError("summary provider")])
        agent.chat("")
        result = self.result()
        self.assertNotEqual(result["status"], "infra_error")
        self.assertEqual(agent.terminal_status, "submitted")
        self.assertTrue(any(kind == "summary_warning" for kind, _ in self.events))
        self.assertEqual(result["termination_reason"], "submitted")
        with self.assertRaises(RuntimeError):
            agent.chat("")

    def test_missing_artifact_and_path_escape_are_not_accepted(self):
        self.assertEqual(missing_artifacts(self.root, ("result.json",)), ["result.json"])
        with self.assertRaises(ValueError):
            missing_artifacts(self.root, ("../outside.json",))

    def test_missing_artifact_after_submit_keeps_scientific_result(self):
        agent = self.agent([[call("submit", circuit_submission())], []])
        agent.chat("")
        original = self.result()
        agent.fail("Missing episode artifacts", force=True)
        result = self.result()
        self.assertEqual(result["status"], "infra_error")
        self.assertEqual(result["scientific_result"], original)

    def test_studio_generates_required_dashboard_for_friction_and_collision(self):
        from phybench.tasks import get_task
        for task_id in ("friction", "collision_1d"):
            with self.subTest(task=task_id):
                output_dir = self.root / task_id
                lab = get_robot_free_plugin(task_id).create_visual_lab(
                    seed=0, output_dir=output_dir, difficulty="L1")
                agent = StudioAgent(task=TASKS[task_id], lab=lab, output_dir=output_dir,
                                    client=Client([[], [], []]), session_mode="benchmark",
                                    update_scene=lambda *args: None, emit=lambda *args: None)
                agent.chat("")
                required = get_task(task_id).track("visual").required_artifacts
                saved_by_agent = tuple(name for name in required if name in
                                       ("result.json", "full_result.json", "transcript.jsonl", "dashboard.html"))
                self.assertEqual(missing_artifacts(output_dir, saved_by_agent), [])
                page = (output_dir / "dashboard.html").read_text(encoding="utf-8")
                self.assertIn(task_id, page)


class SceneOwnershipTests(unittest.TestCase):
    def test_studio_recovers_lease_left_by_previous_process(self):
        with patch.object(server, "_get_json", return_value={
            "ready": True, "active_task": "circuit", "scene_owner": "old-session",
        }) as health, patch.object(server, "_post_json", return_value={"accepted": True}) as post:
            server._recover_stale_scene()
        health.assert_called_once()
        self.assertEqual(post.call_args.args[1], {
            "type": "release_scene", "task": "circuit", "session_id": "old-session",
        })

    def test_studio_ignores_runtime_without_scene_owner(self):
        with patch.object(server, "_get_json", return_value={
            "ready": True, "active_task": "circuit", "scene_owner": "",
        }) as health, patch.object(server, "_post_json") as post:
            server._recover_stale_scene()
        health.assert_called_once()
        post.assert_not_called()

    def test_old_runtime_cannot_grant_scene_ownership(self):
        session = server.Session.__new__(server.Session)
        session.task_id, session.session_id = "circuit", "test"
        session.seed, session.benchmark_difficulty = 0, "L1"
        session.lab, session.emit = object(), lambda *args: None
        with patch.object(server, "_post_json", return_value={"accepted": True}):
            with self.assertRaises(InfrastructureError):
                session.switch_scene(claim=True)

    def test_runtime_rejects_old_task_session_and_external_switch_until_release(self):
        current = [0]
        lease = SceneLease(timeout=10, clock=lambda: current[0])
        state = {"session_id": "first", "active_task": "circuit"}
        claim = {"type": "switch_task", "session_id": "first", "task": "circuit", "claim_scene": True}
        lease.authorize(claim, state)
        lease.commit(claim)
        for command in (
            {"type": "switch_task", "session_id": "second", "task": "circuit"},
            {"type": "switch_task", "session_id": "second", "task": "gravity"},
            {"type": "tool", "session_id": "old", "task": "circuit"},
            {"type": "tool", "session_id": "first", "task": "gravity"},
        ):
            with self.assertRaises(RuntimeError):
                lease.authorize(command, state)
        command = {"type": "release_scene", "session_id": "first", "task": "circuit"}
        lease.authorize(command, state)
        lease.commit(command)
        lease.authorize({"type": "switch_task", "session_id": "second", "task": "gravity"}, state)
        with self.assertRaises(RuntimeError):
            lease.authorize({"type": "tool", "session_id": "old", "task": "circuit"}, state)
        lease.commit(claim)
        current[0] = 11
        lease.authorize({"type": "switch_task", "session_id": "second", "task": "gravity"}, state)

    def test_actual_runtime_checks_ownership_before_reset_or_tool(self):
        path = Path(server.__file__).with_name("isaac_runtime.py")
        tree = ast.parse(path.read_text(encoding="utf-8"))
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "process_command")
        actions = []
        state = {"session_id": "current", "active_task": "circuit", "commands_processed": 0}
        namespace = {"scene_lease": SceneLease(), "state": state, "Any": object,
                     "reset_task": lambda task: actions.append(task), "apply_tool": lambda cmd: actions.append(cmd)}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), namespace)
        with self.assertRaises(RuntimeError):
            namespace["process_command"]({"type": "tool", "session_id": "old", "task": "circuit"})
        self.assertEqual(actions, [])
        self.assertEqual(state["commands_processed"], 0)

    def test_busy_episode_blocks_creation_and_releases_scene_after_provider_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            entered, finish = threading.Event(), threading.Event()
            self.addCleanup(finish.set)
            client = Client([])
            def create(*args, **kwargs):
                entered.set()
                if not finish.wait(5):
                    raise TimeoutError("test cleanup")
                raise TimeoutError("provider")
            client.create = create
            manager = server.SessionManager.__new__(server.SessionManager)
            manager.sessions, manager.lock = {}, threading.RLock()
            manager.base_config, manager.allowed_models = client.config, ("test-model",)
            def control(url, command, **kwargs):
                return {"accepted": True, "scene_owner": command["session_id"]}
            with patch.object(server, "RUN_ROOT", Path(directory)), patch.object(manager, "client_for_model", return_value=client), patch.object(server, "_post_json", side_effect=control) as post:
                session = manager.create("circuit", 1000, "L1")
                session.start_chat("")
                self.assertTrue(entered.wait(3))
                before = post.call_count
                with self.assertRaises(RuntimeError):
                    manager.create("circuit", 1001, "L1")
                with self.assertRaises(RuntimeError):
                    manager.create("gravity", 1000, "L1")
                self.assertEqual(before, post.call_count)
                finish.set()
                deadline = time.monotonic() + 5
                while session.busy and time.monotonic() < deadline:
                    time.sleep(.01)
                self.assertFalse(session.busy)
                manager.create("gravity", 1000, "L1")
                self.assertTrue(any(row.args[1]["type"] == "release_scene" for row in post.call_args_list))
                result = json.loads((session.output_dir / "result.json").read_text(encoding="utf-8"))
                self.assertEqual(result["status"], "infra_error")
                self.assertTrue((session.output_dir / "replay.html").is_file())

    def test_enabled_tasks_are_explicit_and_validated(self):
        self.assertEqual(enabled_task_ids(("a", "b"), "b"), ("b",))
        for value in ("a,a", "c", "a,"):
            with self.assertRaises(ValueError):
                enabled_task_ids(("a", "b"), value)
