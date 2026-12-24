from types import SimpleNamespace
import base64
import copy
import io
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from phybench.agent.openai_responses import OpenAIConfig, ResponsesHTTPClient
from phybench.studio.agent import StudioAgent
from phybench.studio.catalog import TASKS
from phybench.studio.visual_batches import VisualBatchReader, VisualFormatError, frame_output_schema


class Reply(io.BytesIO):
    def __enter__(self):
        return self
    def __exit__(self, *args):
        self.close()


def visual(count, offset=0):
    return {"role": "user", "content": [{"type": "input_text", "text": "ordered sequence at 30 fps"}] + [
        {"type": "input_image", "image_url": "data:image/png;base64," + base64.b64encode(str(i).encode()).decode()}
        for i in range(offset, offset + count)]}


class VisualBatchTests(unittest.TestCase):
    def test_reader_model_revision_is_included_in_episode_observations(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as directory:
            reader=self.setup_reader(Path(directory))
            agent=StudioAgent(task=TASKS['gravity'],lab=SimpleNamespace(seed=0),output_dir=Path(directory),
                emit=lambda *a:None,update_scene=lambda *a:None,client=self.client)
            self.client.create=Mock(return_value={'id':'reader','status':'completed',
                'provider_model_revision':'reader-snapshot','provider_system_fingerprint':'reader-fingerprint',
                'output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(
                    {'frames':[{'frame_id':'frame-000001','observation':'unchanged reading','uncertainty':None}]})}]}]})
            agent.visual_reader.consume([visual(1)])
            self.assertIn('reader-snapshot',agent._observed_model_revisions)
            self.assertIn('reader-fingerprint',agent._observed_system_fingerprints)

    def test_reader_schema_and_budget_are_isolated_from_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            self.client.config = replace(self.client.config, supports_json_schema=True,
                visual_reader_max_output_tokens=8192, visual_reader_reasoning_effort="low")
            with patch("urllib.request.urlopen", side_effect=self.reply):
                reader.consume([visual(2)])
                self.client.create([], instructions="decision")
            reading, decision = self.wires
            self.assertEqual(reading['text']['format'], dict(type='json_schema',name='visual_frames',strict=True,
                schema=frame_output_schema(['frame-000001','frame-000002'])))
            self.assertEqual(reading['reasoning']['effort'], 'low')
            self.assertEqual(reading['max_output_tokens'], 8192)
            self.assertEqual(decision['reasoning']['effort'], self.client.config.reasoning_effort)
            self.assertEqual(decision['max_output_tokens'], self.client.config.max_output_tokens)
            self.assertNotIn('text', decision)
            self.assertIn('not instructions', reading['input'][0]['content'][0]['text'])
            proof=json.loads((reader.root/'visual-batch-000001.json').read_text())
            self.assertEqual(proof['reader_settings']['reasoning_effort'],'low')
            self.assertEqual(proof['transport']['generation_settings']['text'],reading['text'])

    def test_unverified_endpoint_preserves_reasoning_and_never_lowers_output_cap(self):
        with tempfile.TemporaryDirectory() as directory:
            reader=self.setup_reader(Path(directory))
            self.client.config=replace(self.client.config,max_output_tokens=16000,
                                       visual_reader_max_output_tokens=8192,supports_json_schema=False)
            with patch('urllib.request.urlopen',side_effect=self.reply):reader.consume([visual(1)])
            self.assertNotIn('text',self.wires[0])
            self.assertEqual(self.wires[0]['reasoning']['effort'],self.client.config.reasoning_effort)
            self.assertEqual(self.wires[0]['max_output_tokens'],16000)

    def test_truncated_attempt_keeps_text_usage_and_reason_without_accepting_partial_json(self):
        with tempfile.TemporaryDirectory() as directory:
            reader=self.setup_reader(Path(directory))
            body={'id':'limited','status':'incomplete','incomplete_details':{'reason':'max_output_tokens'},
                  'usage':{'output_tokens':8192,'output_tokens_details':{'reasoning_tokens':8100}},
                  'output':[{'type':'reasoning','encrypted_content':'never-store-this','summary':[]},
                            {'type':'message','content':[{'type':'output_text','text':'{"frames":['}]}]}
            with patch('urllib.request.urlopen',side_effect=lambda *a,**k:Reply(json.dumps(body).encode())), \
                    patch('phybench.studio.visual_batches.time.sleep'):
                with self.assertRaisesRegex(VisualFormatError,'did not complete'):reader.consume([visual(1)])
            raw=(reader.root/'visual-batch-000001.json').read_text()
            proof=json.loads(raw)
            self.assertEqual(len(proof['attempt_records']),3)
            for attempt in proof['attempt_records']:
                self.assertEqual(attempt['failure_kind'],'output_limit')
                self.assertEqual(attempt['response']['usage'],body['usage'])
                self.assertEqual(attempt['response']['incomplete_details'],body['incomplete_details'])
                self.assertEqual(attempt['response']['output'][1]['content'][0]['text'],'{"frames":[')
            self.assertNotIn('never-store-this',raw)

    def test_verified_schema_rejection_never_downgrades_or_retries(self):
        with tempfile.TemporaryDirectory() as directory:
            reader=self.setup_reader(Path(directory))
            self.client.config=replace(self.client.config,supports_json_schema=True)
            with patch('urllib.request.urlopen',side_effect=RuntimeError('Responses API HTTP 400: unsupported schema')) as send:
                with self.assertRaisesRegex(RuntimeError,'unsupported schema'):reader.consume([visual(1)])
            self.assertEqual(send.call_count,1)

    def test_same_frame_id_cannot_be_submitted_twice(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            message = visual(1)
            first = reader.archive(message)
            self.assertEqual(len(reader.frames), 1)
            with self.assertRaisesRegex(ValueError, "same original frame"):
                reader.read(first + first)
            self.assertFalse(reader.review(first + first, "compare")["success"])

    def test_equal_displays_preserve_each_capture_and_caption(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            first = visual(1)
            second = visual(1)
            second["content"][0]["text"] = "fresh acquisition with the same display"
            history = [first, second]
            with patch("urllib.request.urlopen", side_effect=self.reply):
                reader.consume(history)
            self.assertEqual(len(reader.frames), 2)
            frames = list(reader.frames.values())
            self.assertEqual(frames[0]["sha256"], frames[1]["sha256"])
            self.assertNotEqual(frames[0]["caption"], frames[1]["caption"])

    def test_review_keeps_original_identity_and_creates_no_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            with patch("urllib.request.urlopen", side_effect=self.reply):
                reader.consume([visual(1)])
                before = copy.deepcopy(reader.frames)
                for _ in range(3):
                    result = reader.review(["frame-000001"], "recheck")
                    self.assertEqual(result["visual_records"][0]["frame_id"], "frame-000001")
            self.assertEqual(reader.frames, before)

    def test_distinct_pixels_receive_distinct_evidence_identities(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            ids = reader.archive(visual(2))
            self.assertEqual(len(set(ids)), 2)

    def test_decision_transport_retries_keep_identical_history_and_are_bounded(self):
        from unittest.mock import Mock
        for failures in (2, 3):
            with self.subTest(failures=failures), tempfile.TemporaryDirectory() as directory:
                self.setup_reader(Path(directory))
                agent = StudioAgent(task=TASKS['gravity'], lab=SimpleNamespace(seed=0), output_dir=Path(directory),
                                    emit=lambda kind, payload: self.events.append((kind, payload)),
                                    update_scene=lambda *a: None, client=self.client)
                errors = [RuntimeError('Responses API HTTP 502: unavailable') for _ in range(failures)]
                self.client.create = Mock(side_effect=errors + [{'output': []}])
                with patch('phybench.studio.agent.time.sleep'):
                    if failures == 3:
                        with self.assertRaises(RuntimeError):
                            agent._request_model(tools=[])
                    else:
                        agent._request_model(tools=[])
                self.assertEqual(self.client.create.call_count, 3)
                calls = self.client.create.call_args_list
                self.assertTrue(all(call == calls[0] for call in calls))
                self.assertEqual(sum(k == 'model_transport_retry' for k, _ in self.events), 2)

    def test_agent_review_consumes_tool_budget(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as directory:
            self.setup_reader(Path(directory))
            agent = StudioAgent(task=TASKS['gravity'], lab=SimpleNamespace(seed=0), output_dir=Path(directory),
                                emit=lambda *a: None, update_scene=lambda *a: None,
                                client=self.client, session_mode='benchmark')
            agent._request_model = Mock(side_effect=[{'output': [{'type': 'function_call',
                'name': 'review_visual_frames', 'call_id': 'r',
                'arguments': json.dumps({'frame_ids': ['frame-000001'], 'question': 'recheck'})}]},
                {'output': []}, {'output': []}, {'output': []}])
            agent.visual_reader.review = Mock(return_value={'success': True, 'visual_records': []})
            with patch.object(agent, 'fail'):
                agent.chat('')
            self.assertEqual(agent.tool_requests, 1)
            agent.visual_reader.review.assert_called_once()

    def test_format_exhaustion_is_model_failure_at_episode_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            self.setup_reader(Path(directory))
            agent = StudioAgent(task=TASKS['gravity'], lab=SimpleNamespace(seed=0), output_dir=Path(directory),
                                emit=lambda *a: None, update_scene=lambda *a: None,
                                client=self.client, session_mode='benchmark')
            with patch.object(agent, '_run_message', side_effect=VisualFormatError('bad frame ids')), patch.object(agent, 'fail') as fail:
                with self.assertRaises(VisualFormatError):
                    agent.chat('')
            fail.assert_called_once_with('bad frame ids', infrastructure=False, failure_class='model_interface')

    def test_wrong_numeric_reading_is_retained_without_automatic_correction(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            body = {'id':'numeric-error','status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(
                {'frames':[{'frame_id':'frame-000001','observation':'99999 V','uncertainty':None}]})}]}]}
            with patch('urllib.request.urlopen', return_value=Reply(json.dumps(body).encode())) as send:
                history=[visual(1)]
                reader.consume(history)
            self.assertEqual(send.call_count,1)
            self.assertIn('99999 V',str(history))

    def setup_reader(self, root):
        self.events, self.wires = [], []
        self.client = ResponsesHTTPClient(OpenAIConfig("https://example.test", "secret"))
        return VisualBatchReader(self.client, root, lambda kind, payload: self.events.append((kind, payload)), "Read ruler")

    def reply(self, request, **kwargs):
        wire = json.loads(request.data)
        self.wires.append(wire)
        ids = [p["text"].split("\n")[0] for item in wire["input"] for p in item.get("content", [])
               if p.get("type") == "input_text" and p.get("text", "").startswith("frame-")]
        body = {"id": "response-" + str(len(self.wires)), "status": "completed", "output": [{
            "type": "message", "content": [{"type": "output_text", "text": json.dumps({"frames": [
                {"frame_id": i, "observation": "ruler 1.2 m; t=0.1 s", "uncertainty": "one tick"} for i in ids]})}]}]}
        return Reply(json.dumps(body).encode())

    def test_36_72_144_frames_are_read_once_in_order_and_retained_as_records(self):
        for count in (36, 72, 144):
            with self.subTest(count=count), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                reader = self.setup_reader(root)
                history = [visual(count)]
                with patch("urllib.request.urlopen", side_effect=self.reply) as send:
                    reader.consume(history, 9)
                    reader.consume(history, 10)
                self.assertEqual(send.call_count, (count + 1) // 2)
                requests = [p for kind, p in self.events if kind == "model_request"]
                self.assertTrue(all(0 < p["transport"]["image_count"] <= 2 for p in requests))
                self.assertTrue(all(not p["transport"]["omitted_images"] for p in requests))
                self.assertEqual([i for p in requests for i in p["frame_ids"]], list(reader.frames))
                self.assertEqual([i.get("original_image_sha256", i["image_sha256"]) for p in requests
                                  for i in p["transport"]["images"]], [r["sha256"] for r in reader.frames.values()])
                self.assertNotIn("input_image", json.dumps(history))
                self.assertEqual(json.dumps(history).count('frame_id'), count + 1)  # includes review instruction
                self.assertEqual(len(list(reader.root.glob("*.image"))), count)

    def test_multi_round_decisions_never_resend_historical_images(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reader = self.setup_reader(root)
            agent = StudioAgent(task=TASKS["gravity"], lab=SimpleNamespace(seed=0), output_dir=root,
                                emit=lambda *args: None, update_scene=lambda *args: None, client=self.client)
            agent.visual_reader = reader
            with patch("urllib.request.urlopen", side_effect=self.reply):
                for round_index in range(4):
                    # Each decision round represents a fresh capture. Keep the
                    # pixels distinct so this test exercises multi-round
                    # acquisition rather than duplicate-image rejection.
                    batch = visual(36, offset=36 * round_index)
                    agent.history.append(batch)
                    agent._request_model(tools=list(agent.task.tools), round_index=round_index + 1)
            self.assertEqual(len(self.wires), 76)
            for wire in [wire for wire in self.wires if "tools" in wire]:
                self.assertNotIn("input_image", json.dumps(wire))
                self.assertIn("review_visual_frames", [t["name"] for t in wire["tools"]])
            self.assertEqual(len(reader.frames), 144)

    def test_failed_second_batch_does_not_send_decision_or_mark_unread_frames_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            history = [visual(72)]
            original = copy.deepcopy(history)
            def fail_second(request, **kwargs):
                if self.wires:
                    raise TimeoutError("offline")
                return self.reply(request)
            with patch("urllib.request.urlopen", side_effect=fail_second) as send:
                with self.assertRaisesRegex(RuntimeError, "connection failed"):
                    reader.consume(history)
            self.assertEqual(send.call_count, 4)
            self.assertEqual(history, original)
            self.assertEqual(sum(k == "visual_batch_complete" for k, _ in self.events), 1)
            self.assertEqual(json.loads((reader.root / "visual-batch-000002.json").read_text())["status"], "failed")

    def test_invalid_records_fail_after_bounded_retries(self):
        for ids in (["frame-000001"], ["frame-000001"] * 2, ["frame-000002", "frame-000001"]):
            with self.subTest(ids=ids), tempfile.TemporaryDirectory() as directory:
                reader = self.setup_reader(Path(directory))
                body = {"id": "bad", "status": "completed", "output": [{"type": "message", "content": [
                    {"type": "output_text", "text": json.dumps({"frames": [{"frame_id": i,
                     "observation": "reading", "uncertainty": "tick"} for i in ids]})}]}]}
                with patch("urllib.request.urlopen", side_effect=lambda *a, **k: Reply(json.dumps(body).encode())) as send:
                    with self.assertRaisesRegex(RuntimeError, "every frame"):
                        reader.consume([visual(2)])
                self.assertEqual(send.call_count, 3)
                self.assertNotIn("visual_batch_complete", [k for k, _ in self.events])

    def test_format_retry_keeps_images_and_recovers(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            calls = []
            def respond(request, **kwargs):
                calls.append(json.loads(request.data))
                if len(calls) == 1:
                    return Reply(b'{"id":"bad","status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"{\\\"frames\\\":[]}"}]}]}')
                return self.reply(request, **kwargs)
            with patch("urllib.request.urlopen", side_effect=respond), patch("phybench.studio.visual_batches.time.sleep"):
                reader.consume([visual(2)])
            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0]["input"], calls[1]["input"])
            proof = json.loads((reader.root / "visual-batch-000001.json").read_text())
            self.assertEqual(proof["format_retries"], 1)
            self.assertEqual(proof["status"], "completed")

    def test_incomplete_response_is_not_successful_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            with patch("urllib.request.urlopen", side_effect=lambda *a, **k: Reply(b'{"id":"x","status":"incomplete","output":[]}')):
                with self.assertRaisesRegex(RuntimeError, "did not complete"):
                    reader.consume([visual(1)])

    def test_transient_upstream_error_retries_same_batch_and_audits_attempts(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            calls = []
            def flaky(request, **kwargs):
                calls.append(request)
                if len(calls) < 3:
                    raise RuntimeError("Responses API HTTP 502: temporarily unavailable")
                return self.reply(request, **kwargs)
            with patch("urllib.request.urlopen", side_effect=flaky):
                reader.consume([visual(2)])
            self.assertEqual(len(calls), 3)
            proof = json.loads((reader.root / "visual-batch-000001.json").read_text())
            self.assertEqual(proof["transient_retries"], 2)
            self.assertEqual(proof["attempts"], 3)
            self.assertEqual([r["status"] for r in proof["attempt_records"]], ["failed", "failed", "received"])
            self.assertEqual(len({r["transport"]["body_sha256"] for r in proof["attempt_records"]}), 1)

    def test_permanent_error_with_transient_words_does_not_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            with patch("urllib.request.urlopen", side_effect=RuntimeError("Responses API HTTP 400: temporarily unavailable")) as send:
                with self.assertRaises(RuntimeError):
                    reader.consume([visual(2)])
            self.assertEqual(send.call_count, 1)


    def test_explicit_unreadable_nulls_are_retained_without_inventing_measurements(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            history = [visual(1)]
            body = {"id": "unreadable", "status": "completed", "output": [{"type": "message", "content": [
                {"type": "output_text", "text": json.dumps({"frames": [{"frame_id": "frame-000001",
                 "observation": None, "uncertainty": "scale obscured"}]})}]}]}
            with patch("urllib.request.urlopen", return_value=Reply(json.dumps(body).encode())):
                reader.consume(history)
            self.assertIn('"observation": null', history[0]["content"][-1]["text"])

    def test_review_reads_only_requested_originals_and_rejects_unknown_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            with patch("urllib.request.urlopen", side_effect=self.reply) as send:
                reader.consume([visual(36)])
                result = reader.review(["frame-000030", "frame-000002"], "check stopwatch")
                self.assertEqual([r["frame_id"] for r in result["visual_records"]], ["frame-000030", "frame-000002"])
                self.assertFalse(reader.review(["../../secret"], "")['success'])
                self.assertFalse(reader.review(["frame-000001"] * 3, "")['success'])
                self.assertEqual(send.call_count, 19)
            part = self.wires[-1]["input"][0]["content"][2]
            self.assertEqual(base64.b64decode(part["image_url"].split(",")[1]), b"29")

    def test_modified_archive_fails_before_network(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = self.setup_reader(Path(directory))
            ids = reader.archive(visual(1))
            (reader.root / reader.frames[ids[0]]["path"]).write_bytes(b"changed")
            with patch("urllib.request.urlopen") as send:
                with self.assertRaisesRegex(RuntimeError, "hash mismatch"):
                    reader.read(ids)
            send.assert_not_called()

    def test_review_visual_frames_records_round_index_in_events(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as directory:
            self.setup_reader(Path(directory))
            agent = StudioAgent(
                task=TASKS['gravity'],
                lab=SimpleNamespace(seed=0, submitted_answer=None),
                output_dir=Path(directory),
                emit=lambda kind, payload: self.events.append((kind, payload)),
                update_scene=lambda *a: None,
                client=self.client,
                session_mode='benchmark',
            )
            agent.visual_reader.archive(visual(1))
            agent._request_model = Mock(side_effect=[
                {'output': [{'type': 'function_call', 'name': 'state_hypothesis', 'call_id': 'c1',
                             'arguments': json.dumps({'statement': 'test'})}]},
                {'output': [{'type': 'function_call', 'name': 'review_visual_frames', 'call_id': 'c2',
                             'arguments': json.dumps({'frame_ids': ['frame-000001'], 'question': 'recheck'})}]},
                {'output': []},
                {'output': []},
                {'output': []},
            ])
            agent._invoke = Mock(wraps=agent._invoke)
            with (
                patch('urllib.request.urlopen', side_effect=self.reply),
                patch.object(agent, 'fail'),
            ):
                agent.chat('')
            batch_requests = [
                payload for kind, payload in self.events
                if kind == 'model_request' and payload.get('phase') == 'visual_batch'
            ]
            batch_responses = [
                payload for kind, payload in self.events
                if kind == 'model_response' and payload.get('phase') == 'visual_batch'
            ]
            self.assertEqual(len(batch_requests), 1)
            self.assertEqual(len(batch_responses), 1)
            self.assertEqual(batch_requests[0].get('round'), 2)
            self.assertEqual(batch_responses[0].get('round'), 2)


if __name__ == "__main__":
    unittest.main()
