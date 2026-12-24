"""Exercise real delayed HTTP responses and deterministic timeout diagnostics."""
import io
import json
import math
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch
from phybench.agent.openai_responses import OpenAIConfig, ResponsesHTTPClient
from phybench.studio.retry_policy import transient_error


class TimeoutTests(unittest.TestCase):
    def test_http_gateway_error_is_audited_without_reading_its_body(self):
        from urllib.error import HTTPError
        class ErrorBody(io.BytesIO):
            def read(self, *args): raise AssertionError('error body must not be read')
        failure = HTTPError('https://example.test', 504, 'Gateway timeout', {}, ErrorBody(b'secret'))
        with patch('urllib.request.urlopen', side_effect=failure):
            with self.assertRaises(RuntimeError) as caught:
                ResponsesHTTPClient(OpenAIConfig('https://example.test', 'test')).create([], instructions='test')
        self.assertTrue(transient_error(caught.exception))
        self.assertEqual(caught.exception.transport_details['http_status'], 504)
        self.assertNotIn('secret', str(caught.exception))

    def test_numeric_retry_preserves_diagnostic_and_identical_history(self):
        from tools.evaluation.run_numerical_model import NumericalAgent
        from types import SimpleNamespace
        history = [{'role': 'user', 'content': 'public observation'}]
        events = []; calls = []
        failure = RuntimeError('Responses API connection failed: timed out')
        failure.transport_details = {'phase': 'waiting_for_response_headers', 'timeout_seconds': 300}
        def create(items, **kwargs):
            calls.append(json.dumps(items, sort_keys=True))
            if len(calls) == 1: raise failure
            return {'output': []}
        agent = object.__new__(NumericalAgent)
        agent.client = SimpleNamespace(create=create)
        agent.history = history
        agent._instructions = lambda: 'test'
        agent._emit_model_request = lambda **kwargs: None
        agent.emit = lambda kind, data: events.append((kind, data))
        with patch('tools.evaluation.run_numerical_model.time.sleep'):
            agent._request_model(tools=[], round_index=4)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0], calls[1])
        self.assertEqual(events[0][1]['transport_details'], failure.transport_details)

    def test_delayed_response_succeeds_with_explicit_budget_and_single_post(self):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args): pass
            def do_POST(self):
                requests.append(self.rfile.read(int(self.headers['Content-Length'])))
                time.sleep(.15)
                body=b'{"id":"slow-response","output":[]}'
                self.send_response(200);self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            audit=[]
            config=OpenAIConfig(f'http://127.0.0.1:{server.server_port}','test',timeout_seconds=1)
            result=ResponsesHTTPClient(config).create([],instructions='test',on_request=audit.append)
            self.assertEqual(result['id'],'slow-response');self.assertEqual(len(requests),1)
            self.assertEqual(audit[0]['timeout_seconds'],1)
            self.assertEqual(audit[0]['automatic_retries'],0)
        finally:server.shutdown();server.server_close();thread.join()

    def test_header_timeout_is_retryable_sanitized_and_never_retried_in_transport(self):
        config=OpenAIConfig('https://example.test','never-log-secret',timeout_seconds=300)
        with patch('urllib.request.urlopen',side_effect=TimeoutError('secret upstream detail')) as send:
            with self.assertRaises(RuntimeError) as caught:ResponsesHTTPClient(config).create([],instructions='test')
        e=caught.exception
        self.assertTrue(transient_error(e));self.assertEqual(send.call_count,1)
        self.assertEqual(e.transport_details['phase'],'waiting_for_response_headers')
        self.assertEqual(e.transport_details['timeout_seconds'],300)
        self.assertNotIn('secret',str(e));self.assertIn('elapsed=',str(e))

    def test_body_timeout_is_distinguished_from_header_wait(self):
        class Response(io.BytesIO):
            def read(self,*args):raise TimeoutError('slow body')
        with patch('urllib.request.urlopen',return_value=Response(b'')):
            with self.assertRaises(RuntimeError) as caught:
                ResponsesHTTPClient(OpenAIConfig('https://example.test','test')).create([],instructions='test')
        self.assertEqual(caught.exception.transport_details['phase'],'reading_response_body')
        self.assertTrue(transient_error(caught.exception))

    def test_invalid_timeouts_rejected_before_request(self):
        for value in [0,-1,math.inf,math.nan]:
            with self.subTest(value=value),self.assertRaises(ValueError):
                OpenAIConfig('https://example.test','test',timeout_seconds=value)
