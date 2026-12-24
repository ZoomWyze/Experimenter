import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from phybench.agent.openai_responses import (
    OpenAIConfig,
    ResponsesHTTPClient,
    image_message,
)


class OpenAIResponsesTests(unittest.TestCase):
    def test_reader_configuration_is_loaded_without_changing_decision_settings(self):
        with patch.dict(os.environ,{'OPENAI_BASE_URL':'https://example.invalid/v1','OPENAI_API_KEY':'test'},clear=True):
            baseline=OpenAIConfig.from_env()
        with patch.dict(os.environ,{'OPENAI_BASE_URL':'https://example.invalid/v1','OPENAI_API_KEY':'test',
            'OPENAI_SUPPORTS_JSON_SCHEMA':'1','OPENAI_VISUAL_READER_MAX_OUTPUT_TOKENS':'12000',
            'OPENAI_VISUAL_READER_REASONING_EFFORT':'low'},clear=True):
            config=OpenAIConfig.from_env()
        self.assertTrue(config.supports_json_schema)
        self.assertEqual((config.visual_reader_max_output_tokens,config.visual_reader_reasoning_effort),(12000,'low'))
        self.assertEqual((config.max_output_tokens,config.reasoning_effort),
                         (baseline.max_output_tokens,baseline.reasoning_effort))
        for kw in ({'visual_reader_max_output_tokens':0},{'visual_reader_max_output_tokens':True},
                   {'supports_json_schema':'yes'},{'visual_reader_reasoning_effort':'unsupported'}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                OpenAIConfig(base_url='https://example.invalid/v1',api_key='test',**kw)

    def test_sampling_controls_are_frozen_in_wire_payload_and_revision_is_verified(self):
        class FakeResponse:
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):return b'{"id":"resp_test","status":"completed","model":"gpt-alias","model_revision":"gpt-snapshot-2026-12-11","system_fingerprint":"backend-7","output":[]}'
        config=OpenAIConfig(base_url='https://api.example/v1',api_key='secret',model='gpt-alias',
            temperature=0.0,top_p=1.0,api_seed=713,model_revision='gpt-snapshot-2026-12-11')
        with patch('phybench.agent.openai_responses.urllib.request.urlopen',return_value=FakeResponse()) as urlopen:
            response=ResponsesHTTPClient(config).create([],instructions='test',tools=[],tool_choice=None)
        payload=json.loads(urlopen.call_args.args[0].data)
        self.assertEqual((payload['temperature'],payload['top_p'],payload['seed']),(0.0,1.0,713))
        self.assertEqual(response['provider_model_revision'],'gpt-snapshot-2026-12-11')
        self.assertEqual(response['provider_system_fingerprint'],'backend-7')

    def test_gpt6sol_medium_omits_sampling_controls_even_if_stale_env_or_constructor_values_exist(self):
        class FakeResponse:
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):return b'{"id":"resp_test","status":"completed","model":"gpt-6-sol","model_revision":"gpt-6-sol","output":[]}'
        with patch.dict(os.environ,{'OPENAI_BASE_URL':'https://api.example/v1','OPENAI_API_KEY':'secret',
            'OPENAI_MODEL':'gpt-6-sol','OPENAI_REASONING_EFFORT':'medium','OPENAI_MODEL_REVISION':'gpt-6-sol',
            'OPENAI_TEMPERATURE':'0','OPENAI_TOP_P':'1'},clear=True):
            config=OpenAIConfig.from_env()
        self.assertIsNone(config.temperature);self.assertIsNone(config.top_p)
        with patch('phybench.agent.openai_responses.urllib.request.urlopen',return_value=FakeResponse()) as urlopen:
            ResponsesHTTPClient(config).create([],instructions='test',tools=[],tool_choice=None)
        payload=json.loads(urlopen.call_args.args[0].data)
        self.assertEqual(payload['reasoning']['effort'],'medium')
        self.assertNotIn('temperature',payload);self.assertNotIn('top_p',payload)

        explicit_off = OpenAIConfig(
            base_url='https://api.example/v1', api_key='secret', model='custom-reasoning',
            temperature=0.5, top_p=0.9, supports_sampling_controls=False,
        )
        self.assertIsNone(explicit_off.temperature)
        self.assertIsNone(explicit_off.top_p)

    def test_frozen_model_revision_rejects_alias_only_or_mismatched_response(self):
        class FakeResponse:
            def __enter__(self):return self
            def __exit__(self,*args):return False
            def read(self,*args):return b'{"id":"resp_test","status":"completed","model":"gpt-alias","output":[]}'
        config=OpenAIConfig(base_url='https://api.example/v1',api_key='secret',model='gpt-alias',
            model_revision='gpt-snapshot-2026-12-11')
        with patch('phybench.agent.openai_responses.urllib.request.urlopen',return_value=FakeResponse()):
            with self.assertRaisesRegex(RuntimeError,'model revision missing or differs'):
                ResponsesHTTPClient(config).create([],instructions='test',tools=[],tool_choice=None)

    def test_config_defaults_are_explicit_and_validated(self):
        config=OpenAIConfig(base_url='https://api.example/v1',api_key='secret')
        self.assertEqual((config.temperature,config.top_p,config.api_seed,config.model_revision),(0.0,1.0,None,''))
        for kw in ({'temperature':float('nan')},{'temperature':-1},{'top_p':0},{'top_p':1.1},{'api_seed':True},{'api_seed':-1}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                OpenAIConfig(base_url='https://api.example/v1',api_key='secret',**kw)

    def test_http_client_identifies_ai4s_experimenter_in_user_agent(self):
        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, *args):
                return b'{"id":"resp_test","status":"completed","output":[]}'

        config = OpenAIConfig(base_url="https://api.example/v1", api_key="secret")
        with patch(
            "phybench.agent.openai_responses.urllib.request.urlopen",
            return_value=FakeResponse(),
        ) as urlopen:
            ResponsesHTTPClient(config).create(
                [{"role": "user", "content": [{"type": "input_text", "text": "hello"}]}],
                instructions="test instructions",
                tools=[],
                tool_choice=None,
            )

        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("User-agent"), "AI4S-Experimenter-Agent-Studio/1.0")

    def test_http_client_does_not_retry_empty_gateway_response(self):
        class FakeResponse:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, *args):
                return self.body

        config = OpenAIConfig(base_url="https://api.example/v1", api_key="secret")
        responses = [
            FakeResponse(b"{}"),
            FakeResponse(b'{"id":"resp_ok","status":"completed","output":[]}'),
        ]
        with patch(
            "phybench.agent.openai_responses.urllib.request.urlopen",
            side_effect=responses,
        ) as urlopen:
            with self.assertRaisesRegex(RuntimeError, "malformed"):
                ResponsesHTTPClient(config).create(
                    [{"role": "user", "content": [{"type": "input_text", "text": "hello"}]}],
                    instructions="test instructions",
                    tools=[],
                    tool_choice=None,
                )

        self.assertEqual(urlopen.call_count, 1)

    def test_config_file_and_nonsecret_url_override(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "openai.env"
            path.write_text(
                "OPENAI_BASE_URL=https://origin.example/v1\n"
                "OPENAI_API_KEY=secret-value\n"
                "OPENAI_MODEL=gpt-5.6-sol\n"
                "OPENAI_MAX_REQUEST_BYTES=700000\n"
                "OPENAI_MAX_MODEL_IMAGES=4\n"
                "OPENAI_TLS_CERT_SHA256=aa:bb\n"
            )
            with patch.dict(
                os.environ,
                {
                    "PHYBENCH_OPENAI_CONFIG": str(path),
                    "PHYBENCH_OPENAI_BASE_URL": "https://host.docker.internal:18443/openai/v1",
                },
                clear=True,
            ):
                config = OpenAIConfig.from_env()
            self.assertEqual(config.api_key, "secret-value")
            self.assertEqual(config.responses_url, "https://host.docker.internal:18443/openai/v1/responses")
            self.assertEqual(config.model, "gpt-5.6-sol")
            self.assertEqual(config.max_request_bytes, 700000)
            self.assertEqual(config.max_model_images, 4)
            self.assertEqual(config.tls_cert_sha256, "aa:bb")

    def test_image_must_stay_under_allowed_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            outside = root.parent / "outside.png"
            outside.write_bytes(b"x")
            result = {
                "success": True,
                "observation": {"camera": "overview", "image_path": str(outside)},
            }
            with patch.dict(os.environ, {"PHYBENCH_IMAGE_ROOT": str(root)}, clear=False):
                with self.assertRaises(RuntimeError):
                    image_message(result)
            outside.unlink()

    def test_request_size_is_bounded_before_gateway(self):
        config = OpenAIConfig(base_url="https://api.example/v1", api_key="secret", max_request_bytes=300)
        client = ResponsesHTTPClient(config)
        with self.assertRaisesRegex(RuntimeError, "OPENAI_MAX_REQUEST_BYTES"):
            client.create(
                [{"role": "user", "content": [{"type": "input_text", "text": "x" * 1000}]}],
                instructions="test instructions",
                tools=[],
                tool_choice=None,
            )

    def test_visual_sequence_is_sampled(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            from PIL import Image
            for index in range(10):
                Image.new('RGB',(16,16),'white').save(root / f"{index}.png")
            result = {"success": True, "observation": {
                "camera": "overview",
                "frames": [{"image_path": str(root / f"{index}.png"), "frame_index": index} for index in range(10)],
            }}
            with patch.dict(os.environ, {"PHYBENCH_IMAGE_ROOT": str(root), "OPENAI_MAX_MODEL_IMAGES": "3"}, clear=False):
                message = image_message(result)
            self.assertEqual(sum(part.get("type") == "input_image" for part in message["content"]), 3)

if __name__ == "__main__":
    unittest.main()
