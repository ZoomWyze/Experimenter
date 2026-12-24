from types import SimpleNamespace
"""Intercept real encoded images to verify byte budgeting and provenance."""
import base64
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

from phybench.agent.openai_responses import OpenAIConfig, ResponsesHTTPClient, image_budget_policy, image_message
from tests.unit.test_transport_contract import Response, message


def png(image):
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


class ImageBudgetTests(unittest.TestCase):
    def request(self, history, limit=900000, **kwargs):
        audit = []
        client = ResponsesHTTPClient(OpenAIConfig("https://example.test", "secret", max_request_bytes=limit))
        with patch("urllib.request.urlopen", return_value=Response(b'{"id":"ok","output":[]}')) as send:
            client.create(history, instructions="Observe the instruments", on_request=audit.append, **kwargs)
        self.assertEqual(send.call_count, 1)
        body = send.call_args.args[0].data
        self.assertLessEqual(len(body), limit)
        self.assertEqual(audit[0]["request_bytes"], len(body))
        self.assertEqual(audit[0]["body_sha256"], hashlib.sha256(body).hexdigest())
        return json.loads(body), audit[0]

    def test_six_large_frames_fit_and_audit_actual_transmitted_bytes(self):
        image = Image.effect_noise((1600, 1000), 30).convert("RGB")
        ImageDraw.Draw(image).text((50, 50), "Instrument reading: 12.345 mA", fill="white", stroke_width=1)
        raw = png(image)
        frame = message(raw)["content"][0]
        history = [message(png(Image.new("RGB", (32, 32), "white"))), {"role": "user", "content": [
            {"type": "input_text", "text": "Ordered views: a b c d e f"},
            *[dict(frame, detail="high") for _ in range(6)]]}]
        original = json.dumps(history)
        self.assertGreater(len(original.encode()), 2808921)
        # Six noisy views must fit without violating the 1024px readability floor.
        wire, audit = self.request(history, limit=1600000)
        self.assertEqual(json.dumps(history), original)
        self.assertEqual(audit["image_count"], 7)
        self.assertEqual(len(audit["omitted_images"]), 0)
        self.assertEqual(wire["input"][0], history[0])
        self.assertEqual(len(audit["transformed_images"]), 6)
        self.assertEqual(wire["input"][1]["content"][0], history[1]["content"][0])
        for index, part in enumerate(wire["input"][1]["content"][1:]):
            data = base64.b64decode(part["image_url"].partition(",")[2])
            self.assertEqual(part["detail"], "high")
            self.assertEqual(audit["images"][index + 1]["image_sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(audit["images"][index + 1]["original_image_sha256"], hashlib.sha256(raw).hexdigest())
            with Image.open(io.BytesIO(data)) as sent:
                self.assertEqual(sent.format, "JPEG")
                self.assertGreaterEqual(max(sent.size), 1024)
                self.assertLessEqual(max(sent.size), 1600)
        self.assertNotIn("base64,", json.dumps(audit))
        self.assertEqual(audit["image_preprocessing"], image_budget_policy())

    def test_small_requests_are_byte_identical(self):
        raw = png(Image.new("RGB", (128, 128), "white"))
        history = [message(raw)]
        wire, audit = self.request(history)
        self.assertEqual(wire["input"], history)
        self.assertEqual(audit["transformed_images"], [])
        self.assertEqual(audit["omitted_images"], [])

    def test_alpha_and_tool_pairs_survive_compression(self):
        image = Image.effect_noise((1600, 1000), 30).convert("RGBA")
        image.putpixel((0, 0), (0, 0, 0, 0))
        history = [{"type": "function_call", "call_id": "c", "name": "observe", "arguments": "{}"},
                   {"type": "function_call_output", "call_id": "c", "output": '{"ok":true}'},
                   message(png(image))]
        wire, audit = self.request(history, limit=500000)
        self.assertEqual(wire["input"][:2], history[:2])
        self.assertEqual(audit["image_count"], 1)
        self.assertEqual(audit["omitted_images"], [])
        self.assertEqual(audit["transformed_images"][0]["original"]["width"], 1600)

    def test_text_only_overflow_explains_why_compression_cannot_help(self):
        client = ResponsesHTTPClient(OpenAIConfig("https://example.test", "secret", max_request_bytes=1000))
        with patch("urllib.request.urlopen") as send:
            with self.assertRaisesRegex(RuntimeError, "non-compressible text/tool/history"):
                client.create([], instructions="x" * 2000)
        send.assert_not_called()

    def test_readability_floor_fails_without_send_audit_or_history_mutation(self):
        history = [message(png(Image.effect_noise((1600, 1000), 30)))]
        original = json.dumps(history)
        audit = []
        client = ResponsesHTTPClient(OpenAIConfig("https://example.test", "secret", max_request_bytes=1000))
        with patch("urllib.request.urlopen") as send:
            with self.assertRaisesRegex(RuntimeError, "1024px / JPEG quality 75 floor"):
                client.create(history, instructions="test", on_request=audit.append)
        send.assert_not_called()
        self.assertEqual(audit, [])
        self.assertEqual(json.dumps(history), original)

    def test_invalid_image_rejected_before_transport(self):
        client = ResponsesHTTPClient(OpenAIConfig("https://example.test", "secret", max_request_bytes=1000))
        with patch("urllib.request.urlopen") as send:
            with self.assertRaisesRegex(RuntimeError, "invalid embedded image"):
                client.create([message(b"not an image" * 1000)], instructions="test")
        send.assert_not_called()

    def test_all_36_frames_and_previous_observation_reach_model_in_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            rows = []
            hashes = []
            for index in range(36):
                raw = png(Image.new("RGB", (320, 180), (index * 7, 100, 150)))
                path = root / f"{index}.png"
                path.write_bytes(raw)
                rows.append({"frame_index": index, "image_path": str(path)})
                hashes.append(hashlib.sha256(raw).hexdigest())
            selected = []
            with patch.dict(os.environ, {}, clear=True):
                current = image_message({"observation": {"frames": rows, "capture_mode": "sequence"}},
                                        allowed_root=root, selected_images=selected)
            self.assertEqual([row["frame_index"] for row in selected], list(range(36)))
            history = [message(rows[0]["image_path"].encode()), current]
            wire, audit = self.request(history)
            self.assertEqual(audit["image_count"], 37)
            self.assertEqual(audit["omitted_images"], [])
            self.assertEqual(wire["input"], history)
            self.assertEqual([p["image_sha256"] for p in audit["images"][1:]], hashes)

    def test_oversized_multi_round_history_keeps_every_image(self):
        raw = png(Image.effect_noise((1600, 1000), 30))
        history = [message(raw), {"type": "function_call", "call_id": "c", "name": "read", "arguments": "{}"},
                   {"type": "function_call_output", "call_id": "c", "output": '{"ok":true}'}, message(raw)]
        wire, audit = self.request(history)
        self.assertEqual(wire["input"][1:3], history[1:3])
        self.assertEqual(audit["image_count"], 2)
        self.assertEqual(len(audit["transformed_images"]), 2)
        self.assertEqual(audit["omitted_images"], [])

    def test_defaults_and_explicit_zero_select_every_frame(self):
        with patch.dict(os.environ, {"OPENAI_BASE_URL": "https://example.test", "OPENAI_API_KEY": "secret"}, clear=True):
            config = OpenAIConfig.from_env()
        self.assertEqual((config.max_request_bytes, config.max_model_images), (16000000, 0))
        from phybench.studio.agent import StudioAgent
        from phybench.studio.catalog import TASKS
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        agent = StudioAgent(task=TASKS["titration"], lab=SimpleNamespace(seed=0), output_dir=Path(directory.name),
                            emit=lambda *args: None, update_scene=lambda *args: None,
                            client=ResponsesHTTPClient(config))
        self.assertEqual(agent.max_model_images, 0)
        self.assertEqual(agent.request_contract()["transport"]["image_sampling"], "all_captured_frames")
        self.assertEqual(agent.request_contract()["transport"]["image_retention"], "all_frames_read_in_batches_with_reviewable_originals")


if __name__ == "__main__":
    unittest.main()
