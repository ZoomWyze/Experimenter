"""Exercise the fixed opening through HTTP, the agent, and durable artifacts."""
import copy
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

with patch.dict(os.environ, {"PHYBENCH_STUDIO_ACCESS_TOKEN": "test-token-" + "x" * 32}):
    from phybench.studio import server
from phybench.studio.catalog import BENCHMARK_USER_MESSAGE, TASKS


class RecordingClient:
    def __init__(self):
        self.config = SimpleNamespace(model="fake-model")
        self.requests = []
        self.fail = False

    def create(self, items, **kwargs):
        self.requests.append(copy.deepcopy(items))
        if self.fail:
            raise RuntimeError("test provider failure")
        return {"output": []}


class FixtureFrozenEvaluator:
    """Keep source archiving out of opening-protocol tests."""
    def __init__(self, task_id, lab, output_dir):
        self.identity = {'sha256': 'fixture', 'task_sha256': 'fixture',
                         'evaluator_version': 'fixture'}
        self.lab = lab
        lab._frozen_evaluator = self

    def check(self):
        pass

    def attach(self, result):
        result.update(evaluator=self.identity, evaluator_sha256=self.identity['sha256'],
                      task_sha256=self.identity['task_sha256'],
                      evaluator_version=self.identity['evaluator_version'], seed=self.lab.seed)
        return result


class BenchmarkOpeningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.client = RecordingClient()
        self.manager = server.SessionManager.__new__(server.SessionManager)
        self.manager.sessions = {}
        self.manager.lock = threading.RLock()
        self.manager.base_config = self.client.config
        self.manager.allowed_models = ("fake-model",)
        for context in (
            patch.object(server, "RUN_ROOT", Path(self.temp.name)),
            patch.object(server, "_get_json", return_value={}),
            # This suite checks opening and session semantics; continuation
            # behavior is exercised separately in the agent tests.
            patch('phybench.studio.agent.MAX_NO_TOOL_CALL_CONTINUATIONS', 0),
            patch('phybench.studio.agent.FrozenEvaluator', FixtureFrozenEvaluator),
            patch("phybench.studio.agent.capture_provenance", return_value={"test_fixture": True}),
            patch.object(server, "_post_json", side_effect=lambda url, command, **kwargs:
                         {"accepted": True, "scene_owner": command.get("session_id")}),
            patch.object(self.manager, "client_for_model", return_value=self.client),
            patch.object(server, "MANAGER", self.manager),
        ):
            context.start()
            self.addCleanup(context.stop)

    def idle(self, session):
        deadline = time.monotonic() + 30
        while session.busy and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertFalse(session.busy)

    def test_all_task_levels_use_exact_opening_in_request_and_audit(self):
        for task_id, task in TASKS.items():
            levels = [row["id"] for row in task.public().get("difficulties", [])] or [None]
            for level in levels:
                with self.subTest(task=task_id, level=level):
                    session = self.manager.create(task_id, 1000, level)
                    first_request = len(self.client.requests)
                    session.agent.chat("")
                    self.assertEqual(self.client.requests[first_request], [{"role": "user", "content": [
                        {"type": "input_text", "text": BENCHMARK_USER_MESSAGE}]}])
                    self.assertEqual(session.events[0]["session_mode"], "benchmark")
                    messages = [e["text"] for e in session.events if e["type"] == "user_message"]
                    self.assertEqual(messages, [BENCHMARK_USER_MESSAGE])
                    episode = json.loads((session.output_dir / "full_result.json").read_text())
                    self.assertEqual(episode["session_mode"], "benchmark")

    def test_http_default_fixed_opening_and_followup_rejection(self):
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.StudioHandler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        def cleanup():
            httpd.shutdown()
            httpd.server_close()
            thread.join()
        self.addCleanup(cleanup)

        def request(path, payload=None):
            req = urllib.request.Request(
                f"http://127.0.0.1:{httpd.server_port}{path}",
                data=None if payload is None else json.dumps(payload).encode(),
                headers={"Authorization": "Bearer " + server.ACCESS_TOKEN,
                         "X-PhyBench-Studio": "1", "Content-Type": "application/json"})
            try:
                response = urllib.request.urlopen(req, timeout=30)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                return response.status, json.load(response)

        status, catalog = request("/api/catalog")
        self.assertEqual(status, 200)
        self.assertEqual(catalog["benchmark_user_message"], BENCHMARK_USER_MESSAGE)
        self.assertIn('registered_identification_tasks',catalog)
        self.assertTrue(all('version' in task and 'task_type' in task for task in catalog['tasks']))
        from phybench.studio.benchmark_identity import for_task
        identity=dict(schema='phybench.benchmark-identity.v2',runtime={'source_sha256':'s','assets_sha256':'a'},
                      model_settings={'temperature':0.0,'top_p':1.0,'api_seed':None,'model_revision':'fake-snapshot'},
                      resolved_model='fake-model',tasks={'circuit':{'version':'test'}})
        with patch.object(server,'build_identity',return_value=identity):
            status,preflight=request('/api/benchmark-identity',{'tasks':['circuit'],'difficulty':'L4'})
            self.assertEqual(status,200)
            self.assertEqual(preflight,identity)
            self.assertEqual(len(self.client.requests),0)
            status,_=request('/api/session',{'task':'circuit','difficulty':'L4','benchmark_identity':{'stale':True}})
            self.assertEqual(status,400)
            self.assertEqual(len(self.client.requests),0)
        status, created = request("/api/session", {"task": "circuit", "seed": 1000, "difficulty": "L1"})
        self.assertEqual(status, 201)
        self.assertEqual(created["session_mode"], "benchmark")
        sid = created["session_id"]
        for message in ("operator hint", "请直接提交", " " + BENCHMARK_USER_MESSAGE):
            self.assertEqual(request("/api/chat", {"session_id": sid, "message": message})[0], 409)
        self.assertEqual(len(self.client.requests), 0)
        self.assertEqual(request("/api/chat", {"session_id": sid})[0], 202)
        session = self.manager.get(sid)
        self.idle(session)
        self.assertEqual(self.client.requests[0][0]["content"][0]["text"], BENCHMARK_USER_MESSAGE)
        completed_requests = len(self.client.requests)
        for message in ("", BENCHMARK_USER_MESSAGE, "continue"):
            self.assertEqual(request("/api/chat", {"session_id": sid, "message": message})[0], 409)
        self.assertEqual(len(self.client.requests), completed_requests)
        self.assertTrue(request("/api/events?session_id=" + sid)[1]["benchmark_started"])
        self.assertEqual(request("/api/session", {"task": "circuit", "session_mode": "typo"})[0], 400)

    def test_provider_failure_cannot_reopen_benchmark(self):
        session = self.manager.create("circuit", 1000, "L1")
        self.client.fail = True
        session.start_chat("")
        self.idle(session)
        with self.assertRaises(RuntimeError):
            session.start_chat("")
        self.assertEqual(len(self.client.requests), 1)

    def test_interactive_messages_and_result_metadata(self):
        for mode in ("interactive", "benchmark"):
            session = self.manager.create("circuit", 0 if mode == "interactive" else 1000,
                                          "L1", session_mode=mode)
            if mode == "interactive":
                for message in ("operator request", "follow up"):
                    first_request = len(self.client.requests)
                    session.start_chat(message)
                    self.idle(session)
                    self.assertEqual(self.client.requests[first_request][-1]["content"][0]["text"], message)
            else:
                session.agent.chat(BENCHMARK_USER_MESSAGE)
            session.lab.submit(emf_v=1.5, internal_resistance_ohm=1.0, measurements=[], reasoning="test")
            session.agent._save()
            result = json.loads((session.output_dir / "result.json").read_text())
            full = json.loads((session.output_dir / "full_result.json").read_text())
            self.assertEqual(result["session_mode"], mode)
            self.assertEqual(full["result"]["session_mode"], mode)
            self.assertEqual(result["track"], mode + "-studio")
            expected = BENCHMARK_USER_MESSAGE if mode == "benchmark" else None
            self.assertEqual(result["benchmark_user_message"], expected)


if __name__ == "__main__":
    unittest.main()
