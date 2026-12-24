import json
import tempfile
import unittest
from pathlib import Path

from phybench.agent.usage import ModelUsage, tool_output_json


class ModelUsageTests(unittest.TestCase):
    def test_all_phases_missing_usage_and_subsets(self):
        ledger = ModelUsage()
        for phase in (None, 'visual_batch', 'final_summary'):
            ledger.observe('model_request', {'phase': phase})
            ledger.observe('model_response', {'phase': phase, 'usage': {
                'input_tokens': 100, 'output_tokens': 20,
                'input_tokens_details': {'cached_tokens': 80},
                'output_tokens_details': {'reasoning_tokens': 10}}})
        ledger.observe('model_request', {'phase': 'visual_batch'})  # transport failure
        ledger.observe('model_request', {})
        ledger.observe('model_response', {'usage': {'input_tokens': 7}})
        total = ledger.snapshot()['totals']
        self.assertEqual((total['requests'], total['responses']), (5, 4))
        self.assertEqual((total['input_tokens'], total['output_tokens']), (307, 60))
        self.assertFalse(total['usage_complete_for_responses'])
        self.assertEqual(total['requests_without_response_event'], 1)

    def test_serialization_keeps_every_pixel_and_reading_exactly(self):
        value = {'spectrum': [[1.2345678901234567, 1e-120, 0.] for _ in range(64)],
                 'reading': {'reading_id': '12', 'unit': '相对', 'value': -0.000001}}
        compact = tool_output_json(value)
        self.assertEqual(json.loads(compact), value)
        self.assertLess(len(compact.encode()), len(json.dumps(value, ensure_ascii=False).encode()))

    def test_numeric_agent_persists_accounting_on_invalid_submission(self):
        from phybench.agent.openai_responses import OpenAIConfig
        from tools.evaluation.run_numerical_model import run_one
        class Client:
            config = OpenAIConfig(base_url='https://example.invalid/v1', api_key='test',model_revision='test-snapshot')
            def create(self, history, **kwargs):
                return {'model': self.config.model,'provider_model_revision':self.config.model_revision,'output': [],
                        'usage': {'input_tokens': 11, 'output_tokens': 2}}
        with tempfile.TemporaryDirectory() as folder:
            result = run_one('circuit', seed=0, difficulty='L1', root=Path(folder), client=Client())
            saved = json.loads((Path(folder) / 'circuit/model_usage.json').read_text())
            from phybench.studio.agent import MAX_NO_TOOL_CALL_CONTINUATIONS
            self.assertEqual(saved['totals']['requests'], 1 + MAX_NO_TOOL_CALL_CONTINUATIONS)
            self.assertEqual(saved['totals']['input_tokens'], 11 * (1 + MAX_NO_TOOL_CALL_CONTINUATIONS))
            self.assertEqual(result['model_usage_at_scoring'], saved)
            self.assertEqual(result['tool_output_encoding'], 'compact-json-lossless-v1')
            self.assertEqual(result['model_revision'],'test-snapshot')
            self.assertEqual(result['observed_model_revisions'],['test-snapshot'])

    def test_visual_reader_and_final_summary_share_the_ledger(self):
        import base64
        from phybench.agent.openai_responses import OpenAIConfig
        from phybench.robot_free.plugins import get_robot_free_plugin
        from phybench.studio.agent import StudioAgent
        from phybench.studio.catalog import TASKS
        from phybench.studio.visual_batches import READ_INSTRUCTIONS
        class Client:
            config = OpenAIConfig(base_url='https://example.invalid/v1', api_key='test',model_revision='test-snapshot')
            def create(self, inputs, **kwargs):
                text = 'Finished.'
                if kwargs['instructions'].startswith(READ_INSTRUCTIONS):
                    text = json.dumps({'frames': [{'frame_id': 'frame-000001',
                        'observation': 'unreadable test image', 'uncertainty': 'test'}]})
                return {'model': self.config.model, 'status': 'completed',
                    'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': text}]}],
                    'usage': {'input_tokens': 11, 'output_tokens': 2}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lab = get_robot_free_plugin('circuit').create_visual_lab(seed=0, output_dir=root)
            agent = StudioAgent(task=TASKS['circuit'], lab=lab, output_dir=root,
                client=Client(), emit=lambda *_: None, update_scene=lambda *_: None)
            ids = agent.visual_reader.archive({'role': 'user', 'content': [
                {'type': 'input_image', 'image_url': 'data:image/png;base64,' +
                    base64.b64encode(b'test fixture, not real visual evidence').decode()}]})
            agent.visual_reader.read(ids)
            agent._final_summary()
            saved = json.loads((root / 'model_usage.json').read_text())
            self.assertEqual(saved['totals']['requests'], 2)
            self.assertEqual(saved['totals']['input_tokens'], 22)
            self.assertEqual(set(saved['phases']), {'visual_batch', 'final_summary'})

    def test_submitted_result_includes_summary_without_rescoring(self):
        from phybench.agent.openai_responses import OpenAIConfig
        from tools.evaluation.run_numerical_model import run_one
        class Client:
            config = OpenAIConfig(base_url='https://example.invalid/v1', api_key='test',model_revision='test-snapshot')
            calls = 0
            def create(self, inputs, **kwargs):
                self.calls += 1
                output = [] if self.calls > 1 else [{'type': 'function_call',
                    'name': 'submit', 'call_id': 'submission', 'arguments': json.dumps({
                        **self.submission, 'reasoning': 'Accounting fixture only.'})}]
                return {'model': self.config.model,'provider_model_revision':self.config.model_revision,'output': output,
                    'usage': {'input_tokens': 11, 'output_tokens': 2}}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            from phybench.robot_free.plugins import get_robot_free_plugin
            plugin = get_robot_free_plugin('circuit')
            lab = plugin.create_lab(seed=0, difficulty='L1', output_dir=root / 'fixture')
            plugin.reference_solve(lab)
            client = Client()
            client.submission = lab._reference_public_submission
            result = run_one('circuit', seed=0, difficulty='L1', root=root, client=client)
            self.assertEqual(result['model_usage_at_scoring']['totals']['requests'], 1)
            self.assertEqual(result['observed_model_revisions'],['test-snapshot'])
            self.assertEqual(result['model_usage']['totals']['requests'], 2)
            self.assertEqual(result['model_usage']['phases']['final_summary']['input_tokens'], 11)
            full = json.loads((root / 'circuit/full_result.json').read_text(encoding='utf-8'))
            self.assertEqual(full['result'], result)
            self.assertEqual(full['model_usage'], result['model_usage'])


if __name__ == '__main__':
    unittest.main()
