import base64
import json
import tempfile
import unittest
from pathlib import Path

from phybench.agent.anthropic_messages import (
    AnthropicConfig,
    AnthropicMessagesClient,
    convert_input,
    convert_output,
    convert_tools,
)
from phybench.studio.agent import StudioAgent
from phybench.studio.catalog import TASKS
from phybench.tasks.titration.robot_free import create_visual_lab

PIXEL = base64.b64encode(b"\x89PNG\r\n\x1a\n").decode()
CONFIG = AnthropicConfig(base_url="http://relay.invalid:8080", api_key="sk-test", model="claude-fable-5")


class ConversionTests(unittest.TestCase):
    def test_reader_configuration_from_environment(self):
        import os
        from unittest.mock import patch
        with patch.dict(os.environ,{'ANTHROPIC_BASE_URL':'https://example.invalid','ANTHROPIC_API_KEY':'test',
            'ANTHROPIC_SUPPORTS_JSON_SCHEMA':'1','ANTHROPIC_VISUAL_READER_MAX_OUTPUT_TOKENS':'12000'},clear=True):
            config=AnthropicConfig.from_env()
        self.assertTrue(config.supports_json_schema)
        self.assertEqual(config.visual_reader_max_output_tokens,12000)
        self.assertEqual(config.max_output_tokens,8192)

    def test_structured_reader_output_uses_anthropic_format_without_changing_thinking(self):
        from dataclasses import replace
        from phybench.studio.visual_batches import VisualBatchReader,frame_output_schema
        seen=[]
        def transport(payload):
            seen.append(payload)
            return {'id':'msg_schema','stop_reason':'end_turn','content':[{'type':'text','text':json.dumps(
                {'frames':[{'frame_id':'frame-000001','observation':'reading 1.2 m','uncertainty':None}]})}]}
        config=replace(CONFIG,supports_json_schema=True,thinking_budget_tokens=1024)
        client=AnthropicMessagesClient(config,transport=transport)
        with tempfile.TemporaryDirectory() as directory:
            reader=VisualBatchReader(client,Path(directory),lambda *a:None,'context')
            ids=reader.archive({'content':[{'type':'input_image','image_url':f'data:image/png;base64,{PIXEL}'}]})
            rows=reader.read(ids)
            client.create([],instructions='decision')
        self.assertEqual(seen[0]['output_config'],{'format':{'type':'json_schema','schema':frame_output_schema(ids)}})
        self.assertEqual(seen[0]['max_tokens'],8192)
        self.assertEqual(seen[0]['thinking'],seen[1]['thinking'])
        self.assertEqual(seen[1]['max_tokens'],8192)
        self.assertNotIn('output_config',seen[1])
        self.assertEqual(rows[0]['observation'],'reading 1.2 m')
        self.assertIsNone(rows[0]['uncertainty'])

    def test_tool_schemas_become_input_schemas(self):
        tools = convert_tools([{ "type": "function", "name": "add_titrant", "description": "dispense", "parameters": {"type": "object", "properties": {"volume_ml": {"type": "number"}}}}])
        self.assertEqual(tools, [{"name": "add_titrant", "description": "dispense", "input_schema": {"type": "object", "properties": {"volume_ml": {"type": "number"}}}}])

    def test_tool_result_and_image_share_one_user_turn(self):
        messages = convert_input([
            {"role": "user", "content": [{"type": "input_text", "text": "开始滴定"}]},
            {"type": "reasoning", "summary": [{"type": "summary_text", "text": "private"}]},
            {"type": "function_call", "call_id": "toolu_1", "name": "add_titrant", "arguments": json.dumps({"volume_ml": 1.0})},
            {"type": "function_call_output", "call_id": "toolu_1", "output": json.dumps({"success": True})},
            {"role": "user", "content": [{"type": "input_text", "text": "读数"}, {"type": "input_image", "image_url": f"data:image/png;base64,{PIXEL}"}]},
        ])
        self.assertEqual([message["role"] for message in messages], ["user", "assistant", "user"])
        self.assertEqual(messages[1]["content"][0]["type"], "tool_use")
        self.assertEqual(messages[1]["content"][0]["id"], "toolu_1")
        final = messages[2]["content"]
        self.assertEqual(final[0]["type"], "tool_result")
        self.assertEqual(final[-1], {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": PIXEL}})
        self.assertNotIn("private", json.dumps(messages))

    def test_response_blocks_become_responses_items(self):
        output = convert_output({
            "content": [
                {"type": "thinking", "thinking": "private chain of thought"},
                {"type": "text", "text": "先取一份样品。"},
                {"type": "tool_use", "id": "toolu_9", "name": "prepare_sample", "input": {"decision_summary": "取样"}},
            ]
        })
        self.assertEqual([item.get("type") for item in output], ["message", "function_call"])
        self.assertNotIn("private chain of thought", json.dumps(output))
        self.assertEqual(json.loads(output[1]["arguments"]), {"decision_summary": "取样"})

    def test_create_builds_messages_payload(self):
        seen = {}

        def transport(payload):
            seen.update(payload)
            return {"id": "msg_1", "model": "claude-fable-5", "model_revision":"claude-fable-5-2026-12-11", "system_fingerprint":"relay-3", "stop_reason": "end_turn", "usage": {"input_tokens": 10}, "content": [{"type": "text", "text": "ok"}]}

        config=AnthropicConfig(base_url=CONFIG.base_url,api_key=CONFIG.api_key,model=CONFIG.model,
            temperature=0.0,top_p=1.0,api_seed=43,model_revision='claude-fable-5-2026-12-11')
        client = AnthropicMessagesClient(config, transport=transport)
        response = client.create(
            [{"role": "user", "content": [{"type": "input_text", "text": "hi"}]}],
            instructions="be a careful experimenter",
            tools=[{"type": "function", "name": "help", "description": "", "parameters": {"type": "object", "properties": {}}}],
        )
        self.assertEqual(seen["model"], "claude-fable-5")
        self.assertEqual(seen["temperature"], 0.0)
        self.assertNotIn("top_p", seen)
        self.assertNotIn("seed", seen)
        self.assertEqual(seen["system"][-1]["text"], "be a careful experimenter")
        self.assertEqual(seen["tool_choice"], {"type": "auto", "disable_parallel_tool_use": True})
        self.assertNotIn("thinking", seen)
        self.assertEqual(response["id"], "msg_1")
        self.assertEqual(response['provider_model_revision'],'claude-fable-5-2026-12-11')
        self.assertEqual(response['provider_system_fingerprint'],'relay-3')
        self.assertEqual(response["output"][0]["content"][0]["text"], "ok")

    def test_transport_errors_are_reported(self):
        client = AnthropicMessagesClient(CONFIG, transport=lambda payload: {"type": "error", "error": {"message": "no accounts"}})
        with self.assertRaises(RuntimeError) as raised:
            client.create([], instructions="x")
        self.assertIn("no accounts", str(raised.exception))

    def test_reasoning_effort_is_accepted_without_type_error_and_audited(self):
        from dataclasses import replace
        seen_audit = []
        client = AnthropicMessagesClient(
            replace(CONFIG, thinking_budget_tokens=0),
            transport=lambda payload: {"id": "msg_re", "stop_reason": "end_turn", "content": [{"type": "text", "text": "ok"}]},
        )
        res = client.create(
            [{"role": "user", "content": [{"type": "input_text", "text": "hi"}]}],
            instructions="read pixels",
            reasoning_effort="low",
            on_request=seen_audit.append,
        )
        self.assertEqual(res["id"], "msg_re")
        self.assertEqual(seen_audit[0]["generation_settings"]["requested_reasoning_effort"], "low")

    def test_sampling_and_thinking_combinations(self):
        from dataclasses import replace
        payloads = []

        def transport(payload):
            payloads.append(payload)
            return {"id": "msg_s", "stop_reason": "end_turn", "content": [{"type": "text", "text": "ok"}]}

        # 1) thinking enabled + temperature=0.0 + top_p=0.9 + api_seed=42 -> omits temperature, top_p, seed
        cfg1 = replace(CONFIG, thinking_budget_tokens=1024, temperature=0.0, top_p=0.9, api_seed=42)
        AnthropicMessagesClient(cfg1, transport=transport).create([], instructions="x")
        self.assertIn("thinking", payloads[-1])
        self.assertNotIn("temperature", payloads[-1])
        self.assertNotIn("top_p", payloads[-1])
        self.assertNotIn("seed", payloads[-1])

        # 2) thinking disabled + top_p=0.9 + temperature=None -> sends top_p only
        cfg2 = replace(CONFIG, thinking_budget_tokens=0, temperature=None, top_p=0.9, api_seed=42)
        AnthropicMessagesClient(cfg2, transport=transport).create([], instructions="x")
        self.assertNotIn("temperature", payloads[-1])
        self.assertEqual(payloads[-1]["top_p"], 0.9)
        self.assertNotIn("seed", payloads[-1])

    def test_tool_choice_translation(self):
        payloads = []
        tools = [{"type": "function", "name": "submit", "description": "d", "parameters": {"type": "object", "properties": {}}}]

        def transport(payload):
            payloads.append(payload)
            return {"id": "msg_tc", "stop_reason": "end_turn", "content": [{"type": "text", "text": "ok"}]}

        client = AnthropicMessagesClient(CONFIG, transport=transport)
        for choice, expected in (
            ("required", {"type": "any", "disable_parallel_tool_use": True}),
            ("auto", {"type": "auto", "disable_parallel_tool_use": True}),
            ("none", {"type": "none"}),
            ("submit", {"type": "tool", "name": "submit", "disable_parallel_tool_use": True}),
        ):
            client.create([], instructions="x", tools=tools, tool_choice=choice)
            self.assertEqual(payloads[-1]["tool_choice"], expected)

    def test_http_errors_attach_sanitized_transport_details_without_raw_body_leak(self):
        import io
        import urllib.error
        from unittest.mock import patch

        client = AnthropicMessagesClient(CONFIG)

        # Structured JSON 429 error
        json_body = json.dumps({
            "type": "error",
            "request_id": "req_123",
            "error": {"type": "rate_limit_error", "message": "Rate limit exceeded"},
        }).encode("utf-8")
        err_json = urllib.error.HTTPError(
            CONFIG.messages_url, 429, "Too Many Requests", {"x-request-id": "req_hdr"}, io.BytesIO(json_body)
        )
        with patch("urllib.request.urlopen", side_effect=err_json):
            with self.assertRaises(RuntimeError) as ctx:
                client.create([], instructions="x")
        details = getattr(ctx.exception, "transport_details", None)
        self.assertIsNotNone(details)
        self.assertEqual(details["kind"], "http")
        self.assertEqual(details["http_status"], 429)
        self.assertEqual(details["provider_request_id"], "req_hdr")
        self.assertEqual(details["error_type"], "rate_limit_error")
        self.assertEqual(details["error_message"], "Rate limit exceeded")

        # Oversized HTML 502 error must not leak raw body
        secret_marker = "SECRET_TOKEN_SHOULD_NOT_LEAK"
        html_body = ("<html><body>" + ("x" * 6000) + secret_marker + "</body></html>").encode("utf-8")
        err_html = urllib.error.HTTPError(
            CONFIG.messages_url, 502, "Bad Gateway", {}, io.BytesIO(html_body)
        )
        with patch("urllib.request.urlopen", side_effect=err_html):
            with self.assertRaises(RuntimeError) as ctx2:
                client.create([], instructions="x")
        self.assertNotIn(secret_marker, str(ctx2.exception))
        details2 = getattr(ctx2.exception, "transport_details", None)
        self.assertEqual(details2["http_status"], 502)
        self.assertNotIn(secret_marker, json.dumps(details2))

    def test_image_budget_downsamples_when_exceeding_max_request_bytes(self):
        import io
        from dataclasses import replace
        from PIL import Image

        # Create a noisy high-res PNG so uncompressed PNG exceeds a tight max_request_bytes
        img = Image.effect_noise((1400, 1400), 64).convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        big_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        items = [{"role": "user", "content": [
            {"type": "input_text", "text": "read dial"},
            {"type": "input_image", "image_url": f"data:image/png;base64,{big_b64}"},
        ]}]
        raw_size = len(big_b64)
        limit = max(200_000, raw_size // 2)
        seen = []

        def transport(payload):
            seen.append(payload)
            return {"id": "msg_img", "stop_reason": "end_turn", "content": [{"type": "text", "text": "ok"}]}

        client = AnthropicMessagesClient(replace(CONFIG, max_request_bytes=limit), transport=transport)
        client.create(items, instructions="inspect")
        sent_block = seen[0]["messages"][0]["content"][1]
        self.assertEqual(sent_block["source"]["media_type"], "image/jpeg")
        self.assertLess(len(sent_block["source"]["data"]), len(big_b64))
        # Original caller items remain untouched
        self.assertTrue(items[0]["content"][1]["image_url"].startswith("data:image/png;base64,"))


class StudioLoopTests(unittest.TestCase):
    def test_claude_client_drives_a_titration_turn(self):
        replies = [
            {"id": "msg_1", "content": [
                {"type": "text", "text": "先取一份新样品。"},
                {"type": "tool_use", "id": "toolu_a", "name": "prepare_sample", "input": {"decision_summary": "取新样品并读初读数"}},
            ]},
            {"id": "msg_2", "content": [
                {"type": "tool_use", "id": "toolu_b", "name": "add_titrant", "input": {"volume_ml": 5.0, "decision_summary": "粗滴定位突跃"}},
            ]},
            {"id": "msg_3", "content": [{"type": "text", "text": "已完成两步，等待下一步指令。"}]},
        ]
        payloads = []

        def transport(payload):
            payloads.append(payload)
            if not payload.get("tools"):
                ids = [p["text"].split("\n")[0] for m in payload["messages"] for p in m["content"]
                       if p.get("type") == "text" and p.get("text", "").startswith("frame-")]
                return {"id": "reader", "stop_reason": "end_turn", "content": [{"type": "text", "text":
                    json.dumps({"frames": [{"frame_id": i, "observation": "unreadable", "uncertainty": "test"} for i in ids]})}]}
            return replies.pop(0)

        events = []
        with tempfile.TemporaryDirectory() as directory:
            # An old-style folder name that carries the level must not reach Claude.
            root = Path(directory) / "20261009-120000-titration-l3-claude-fable-5-abcdef"
            (root / "frames").mkdir(parents=True)
            lab = create_visual_lab(seed=0, output_dir=root, difficulty="L3")

            def capture_scene(name, arguments, result):
                from PIL import Image
                image = root / "frames" / f"{name}.png"
                Image.new('RGB', (2, 2), (20, 40, 60)).save(image)
                result.setdefault("observation", {}).update({"camera": "readout", "image_path": str(image)})
                return {"accepted": True}

            agent = StudioAgent(
                task=TASKS["titration"],
                lab=lab,
                output_dir=root,
                emit=lambda name, payload: events.append((name, payload)),
                update_scene=capture_scene,
                client=AnthropicMessagesClient(CONFIG, transport=transport),
            )
            agent.chat("先取一份样品，再粗滴一次。")
            samples = lab.samples

        self.assertEqual(len(payloads), 5)
        self.assertEqual(len(samples), 1)
        self.assertEqual(len(samples[0]["readings"]), 1)
        tool_names = [payload["name"] for name, payload in events if name == "tool_call"]
        self.assertEqual(tool_names, ["prepare_sample", "add_titrant"])
        # The second request must carry the first tool result back to Claude.
        second = payloads[2]["messages"]
        self.assertTrue(any(block.get("type") == "tool_result" and block.get("tool_use_id") == "toolu_a" for message in second for block in message["content"]))
        sent = json.dumps(payloads, ensure_ascii=False)
        self.assertIn("frames/prepare_sample.png", sent)
        self.assertTrue(any(block.get('type') == 'image' for payload in payloads
                            for message in payload['messages'] for block in message['content']))
        self.assertNotIn(root.name, sent)
        self.assertEqual(agent.model, "claude-fable-5")


if __name__ == "__main__":
    unittest.main()
