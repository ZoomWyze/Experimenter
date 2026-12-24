from types import SimpleNamespace
"""Check the single-attempt contract against intercepted serialized requests."""
import base64
import hashlib
import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from phybench.agent.openai_responses import OpenAIConfig, ResponsesHTTPClient, image_message
from phybench.agent.anthropic_messages import AnthropicConfig, AnthropicMessagesClient
from phybench.studio.agent import StudioAgent
from phybench.studio.catalog import TASKS
from phybench.core.provenance import fingerprint


def message(data):
    return {"role": "user", "content": [{"type": "input_image", "image_url":
        "data:image/png;base64," + base64.b64encode(data).decode()}]}


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class TransportContractTests(unittest.TestCase):
    def clients(self):
        return [ResponsesHTTPClient(OpenAIConfig("https://example.test/v1", "secret")),
                AnthropicMessagesClient(AnthropicConfig("https://example.test", "secret"))]

    def test_transient_errors_make_one_attempt_for_both_providers(self):
        for client in self.clients():
            for status in [408, 409, 429, 500, 502, 503, 504]:
                with self.subTest(provider=type(client).__name__, status=status):
                    audit = []
                    error = urllib.error.HTTPError("https://example.test", status, "failed", {}, io.BytesIO(b"busy"))
                    with patch("urllib.request.urlopen", side_effect=error) as send:
                        with self.assertRaisesRegex(RuntimeError, str(status)):
                            client.create([], instructions="test", on_request=audit.append)
                    self.assertEqual(send.call_count, 1)
                    self.assertEqual(len(audit), 1)
                    self.assertEqual(audit[0]["automatic_retries"], 0)

    def test_connection_errors_make_one_attempt(self):
        for client in self.clients():
            for error in [TimeoutError("timeout"), urllib.error.URLError("offline")]:
                with self.subTest(provider=type(client).__name__, error=type(error).__name__):
                    with patch("urllib.request.urlopen", side_effect=error) as send:
                        with self.assertRaisesRegex(RuntimeError, "connection failed"):
                            client.create([], instructions="test")
                    self.assertEqual(send.call_count, 1)

    def test_malformed_json_makes_one_attempt(self):
        for client in self.clients():
            for body in [b"{}", b"not-json"]:
                with self.subTest(provider=type(client).__name__, body=body):
                    with patch("urllib.request.urlopen", return_value=Response(body)) as send:
                        with self.assertRaises((RuntimeError, ValueError)):
                            client.create([], instructions="test")
                    self.assertEqual(send.call_count, 1)

    def test_history_audit_matches_wire_without_mutating_history(self):
        client = ResponsesHTTPClient(OpenAIConfig("https://example.test", "secret", max_request_bytes=5000))
        history = [message(b"old" * 400), message(b"new" * 400),
                   {"type": "reasoning", "encrypted_content": "private-reasoning", "summary": []}]
        original = json.dumps(history)
        audit = []
        with patch("urllib.request.urlopen", return_value=Response(b'{"id":"ok","output":[]}')) as send:
            client.create(history, instructions="test", on_request=audit.append)
        body = send.call_args.args[0].data
        wire = json.loads(body)
        self.assertEqual(json.dumps(history), original)
        self.assertEqual(sum(p["type"] == "input_image" for i in wire["input"] for p in i.get("content", [])), 2)
        record = audit[0]
        self.assertEqual(record["image_count"], 2)
        self.assertEqual(record["images"][0]["image_sha256"], hashlib.sha256(b"old" * 400).hexdigest())
        self.assertEqual(record["images"][1]["image_sha256"], hashlib.sha256(b"new" * 400).hexdigest())
        self.assertEqual(record["omitted_images"], [])
        self.assertEqual(record["request_bytes"], len(body))
        self.assertEqual(record["body_sha256"], hashlib.sha256(body).hexdigest())
        self.assertNotIn("private-reasoning", json.dumps(record))
        self.assertNotIn("base64,", json.dumps(record))

    def test_anthropic_audit_matches_translated_wire(self):
        client = self.clients()[1]
        history = [message(b"png"), {"type": "function_call", "call_id": "c", "name": "inspect", "arguments": "{}"}]
        audit = []
        with patch("urllib.request.urlopen", return_value=Response(b'{"id":"ok","content":[]}')) as send:
            client.create(history, instructions="test", on_request=audit.append)
        body = send.call_args.args[0].data
        self.assertEqual(audit[0]["body_sha256"], hashlib.sha256(body).hexdigest())
        self.assertEqual(audit[0]["images"][0]["image_sha256"], hashlib.sha256(b"png").hexdigest())
        self.assertEqual(audit[0]["messages"][1]["content"][0]["type"], "tool_use")
        self.assertNotIn("base64,", json.dumps(audit))

    def test_oversized_request_is_not_logged_as_sent(self):
        audit = []
        client = ResponsesHTTPClient(OpenAIConfig("https://example.test", "secret", max_request_bytes=1))
        with patch("urllib.request.urlopen") as send:
            with self.assertRaisesRegex(RuntimeError, "too large"):
                client.create([], instructions="test", on_request=audit.append)
        self.assertFalse(send.called)
        self.assertEqual(audit, [])

    def test_environment_size_and_sampling_overrides_are_effective(self):
        with patch.dict(os.environ, {"OPENAI_BASE_URL": "https://example.test", "OPENAI_API_KEY": "secret",
                                    "OPENAI_MAX_REQUEST_BYTES": "1234", "OPENAI_MAX_MODEL_IMAGES": "2"}, clear=True):
            config = OpenAIConfig.from_env()
        self.assertEqual((config.max_request_bytes, config.max_model_images), (1234, 2))

    def test_selected_frames_have_matching_paths_indices_and_hashes(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            frames = []
            for index in range(10):
                path = root / f"{index}.png"
                Image.new('RGB', (2, 2), (index, 0, 0)).save(path)
                frames.append({"image_path": str(path), "frame_index": index})
            selected = []
            result = image_message({"observation": {"frames": frames}}, allowed_root=root,
                                   max_images=3, selected_images=selected)
            self.assertEqual([row["frame_index"] for row in selected], [0, 4, 9])
            self.assertEqual(len(result["content"]), 4)
            for row in selected:
                self.assertEqual(row["image_sha256"], hashlib.sha256(Path(row["image_path"]).read_bytes()).hexdigest())

    def test_studio_regular_and_summary_requests_use_finalized_audit(self):
        with tempfile.TemporaryDirectory() as directory:
            events = []
            client = self.clients()[0]
            agent = StudioAgent(task=TASKS["titration"], lab=SimpleNamespace(seed=0), output_dir=Path(directory),
                                emit=lambda kind, data: events.append((kind, data)),
                                update_scene=lambda *args: None, client=client)
            agent.history = [{"role": "user", "content": [{"type": "input_text", "text": "observations"}]}]
            for phase in [None, "final_summary"]:
                with patch("urllib.request.urlopen", side_effect=TimeoutError("offline")) as send:
                    with self.assertRaises(RuntimeError):
                        if phase:
                            agent._final_summary()
                        else:
                            agent._request_model(tools=[], round_index=1)
                request = events[-1][1]
                self.assertEqual(events[-1][0], "model_request")
                self.assertEqual(request["audit_scope"], "finalized_request")
                self.assertEqual(request["transport"]["body_sha256"], hashlib.sha256(send.call_args.args[0].data).hexdigest())
            self.assertEqual(events[-1][1]["phase"], "final_summary")

    def test_image_limits_are_bound_to_contract_fingerprint(self):
        def contract(size, images):
            tmp = tempfile.mkdtemp()
            self.addCleanup(lambda: __import__("shutil").rmtree(tmp, ignore_errors=True))
            agent = StudioAgent(task=TASKS["titration"], lab=SimpleNamespace(seed=0), output_dir=Path(tmp),
                                emit=lambda *args: None, update_scene=lambda *args: None,
                                client=ResponsesHTTPClient(OpenAIConfig("https://example.test", "secret",
                                                                       max_request_bytes=size, max_model_images=images)))
            return agent.request_contract()
        original = contract(900000, 6)
        self.assertEqual(original["transport"]["automatic_retries"], 0)
        self.assertNotEqual(fingerprint(original), fingerprint(contract(700000, 6)))
        self.assertNotEqual(fingerprint(original), fingerprint(contract(900000, 3)))


if __name__ == "__main__":
    unittest.main()
