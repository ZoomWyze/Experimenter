import base64
import io
import json
import os
import tempfile
import unittest
import urllib.error
from dataclasses import replace
from unittest.mock import patch

from phybench.agent.factory import build_model_client_from_env
from phybench.agent.openai_chat_completions import ChatCompletionsHTTPClient
from phybench.agent.openai_responses import OpenAIConfig
from phybench.studio.retry_policy import retry_delay_seconds


class ChatCompletionsTests(unittest.TestCase):
    def setUp(self):
        self.config = OpenAIConfig(
            base_url="https://compat.example/v1",
            api_key="test-key",
            model="qwen3-coder",
            model_revision="qwen3-coder",
        )

    def test_factory_selects_chat_completions_from_api_mode_env(self):
        with patch.dict(
            os.environ,
            {
                "OPENAI_BASE_URL": "https://compat.example/v1",
                "OPENAI_API_KEY": "test-key",
                "OPENAI_MODEL": "deepseek-reasoner",
                "OPENAI_API_MODE": "chat_completions",
                "OPENAI_SEND_REASONING": "0",
                "OPENAI_SEND_PARALLEL_TOOL_CALLS": "0",
            },
            clear=True,
        ):
            client = build_model_client_from_env()
        self.assertIsInstance(client, ChatCompletionsHTTPClient)
        self.assertFalse(client.config.send_reasoning)
        self.assertFalse(client.config.send_parallel_tool_calls)

    def test_create_translates_messages_tools_and_omits_disabled_fields(self):
        seen = []

        def transport(payload):
            seen.append(payload)
            return {
                "id": "chatcmpl_1",
                "model": "qwen3-coder",
                "choices": [
                    {
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": "Checking sensor.",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {"name": "read_sensor", "arguments": '{"channel": 1}'},
                                }
                            ],
                        },
                    }
                ],
                "usage": {
                    "prompt_tokens": 120,
                    "completion_tokens": 45,
                    "completion_tokens_details": {"reasoning_tokens": 20},
                },
            }

        cfg = replace(self.config, send_reasoning=False, send_parallel_tool_calls=False)
        client = ChatCompletionsHTTPClient(cfg, transport=transport)
        res = client.create(
            [
                {"role": "user", "content": [{"type": "input_text", "text": "start"}]},
                {"type": "function_call", "call_id": "c0", "name": "help", "arguments": "{}"},
                {"type": "function_call_output", "call_id": "c0", "output": '{"ok": true}'},
            ],
            instructions="system prompt",
            tools=[{"type": "function", "name": "read_sensor", "description": "read", "parameters": {"type": "object"}}],
            tool_choice="auto",
        )
        wire = seen[0]
        self.assertEqual(wire["messages"][0], {"role": "system", "content": "system prompt"})
        self.assertEqual(wire["messages"][2]["tool_calls"][0]["id"], "c0")
        self.assertEqual(wire["messages"][3], {"role": "tool", "tool_call_id": "c0", "content": '{"ok": true}'})
        self.assertNotIn("reasoning_effort", wire)
        self.assertNotIn("parallel_tool_calls", wire)
        self.assertEqual(res["status"], "completed")
        self.assertEqual(res["usage"]["input_tokens"], 120)
        self.assertEqual(res["usage"]["output_tokens"], 45)
        self.assertEqual(res["usage"]["output_tokens_details"]["reasoning_tokens"], 20)
        self.assertEqual(res["output"][1]["type"], "function_call")
        self.assertEqual(res["output"][1]["name"], "read_sensor")

    def test_length_finish_reason_maps_to_incomplete(self):
        client = ChatCompletionsHTTPClient(
            self.config,
            transport=lambda p: {
                "id": "chatcmpl_len",
                "model": "qwen3-coder",
                "choices": [{"finish_reason": "length", "message": {"role": "assistant", "content": "partial"}}],
            },
        )
        res = client.create([], instructions="x")
        self.assertEqual(res["status"], "incomplete")
        self.assertEqual(res["incomplete_details"], {"reason": "max_output_tokens"})

    def test_http_429_retry_after_propagates_to_retry_delay_seconds(self):
        err = urllib.error.HTTPError(
            "https://compat.example/v1/chat/completions",
            429,
            "Too Many Requests",
            {"Retry-After": "4.5", "x-request-id": "req_429"},
            io.BytesIO(json.dumps({"error": {"type": "rate_limit", "message": "slow down"}}).encode("utf-8")),
        )
        client = ChatCompletionsHTTPClient(self.config)
        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as ctx:
                client.create([], instructions="x")
        details = getattr(ctx.exception, "transport_details", {})
        self.assertEqual(details["http_status"], 429)
        self.assertEqual(details["retry_after_seconds"], 4.5)
        self.assertEqual(retry_delay_seconds(0, ctx.exception), 4.5)
        self.assertEqual(retry_delay_seconds(2), 3.0)

    def test_image_budget_downsamples_chat_completions_images(self):
        from PIL import Image

        img = Image.effect_noise((1200, 1200), 64).convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        big_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        items = [
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": "read"},
                    {"type": "input_image", "image_url": f"data:image/png;base64,{big_b64}"},
                ],
            }
        ]
        seen = []
        client = ChatCompletionsHTTPClient(
            replace(self.config, max_request_bytes=max(200_000, len(big_b64) // 2)),
            transport=lambda p: (seen.append(p) or {
                "id": "chatcmpl_img",
                "model": "qwen3-coder",
                "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "ok"}}],
            }),
        )
        client.create(items, instructions="inspect")
        sent_url = seen[0]["messages"][1]["content"][1]["image_url"]["url"]
        self.assertTrue(sent_url.startswith("data:image/jpeg;base64,"))
        self.assertLess(len(sent_url), len(big_b64))


if __name__ == "__main__":
    unittest.main()
