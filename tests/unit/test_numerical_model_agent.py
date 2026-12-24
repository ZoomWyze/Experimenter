import json
import tempfile
import unittest
from pathlib import Path
from phybench.agent.openai_responses import OpenAIConfig
from tools.evaluation.run_numerical_model import TASK_IDS, numeric_task, run_one
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.robot_free.isolation import public_tools, dispatch


class NumericalModelTests(unittest.TestCase):
    def test_run_one_requires_model_revision_by_default_before_creating_output(self):
        from phybench.agent.openai_responses import OpenAIConfig
        from tools.evaluation.run_numerical_model import run_one
        import tempfile
        from pathlib import Path
        client=type('Client',(),{'config':OpenAIConfig('https://example.invalid/v1','test')})()
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)/'new-output'
            with self.assertRaisesRegex(RuntimeError,'immutable OPENAI_MODEL_REVISION'):
                run_one('circuit',seed=1000,difficulty='L3',root=root,client=client)
            self.assertFalse(root.exists())

    def test_identification_science_and_submit_contracts_match_visual(self):
        from phybench.tasks import get_task
        from phybench.studio.catalog import TASKS
        with tempfile.TemporaryDirectory() as folder:
            for name in TASK_IDS:
                metadata = get_task(name).metadata
                if metadata.get('task_type') != 'identification':
                    continue
                for level in ('L1', 'L2', 'L3'):
                    with self.subTest(task=name, level=level):
                        lab = get_robot_free_plugin(name).create_lab(
                            seed=17, difficulty=level, output_dir=Path(folder)/name/level)
                        adapted = numeric_task(name, lab)
                        self.assertEqual(adapted.task_prompt, TASKS[name].task_prompt)
                        submit = lambda task: next(t for t in task.tools if t['name'] == 'submit')
                        self.assertEqual(submit(adapted)['parameters'], submit(TASKS[name])['parameters'])
                        self.assertEqual(lab.transcript, [])

    def test_preparation_prompts_match_visual_without_appended_help(self):
        from phybench.tasks import get_task
        from phybench.studio.catalog import TASKS
        checked = 0
        with tempfile.TemporaryDirectory() as folder:
            for name in TASK_IDS:
                metadata = get_task(name).metadata
                if metadata.get('task_type') != 'preparation' or metadata.get('evaluation_protocol') != 'scientific-result-only-v1':
                    continue
                for level in ('L1', 'L2', 'L3', 'L4'):
                    with self.subTest(task=name, level=level):
                        lab = get_robot_free_plugin(name).create_lab(
                            seed=17, difficulty=level, output_dir=Path(folder)/name/level)
                        adapted = numeric_task(name, lab)
                        self.assertEqual(adapted.task_prompt, TASKS[name].task_prompt)
                        self.assertEqual(lab.transcript, [])
                        checked += 1
        self.assertGreater(checked, 0, 'formal preparation tasks must be exercised')

    def test_numeric_adapter_preserves_scientific_tool_descriptions(self):
        from phybench.studio.catalog import TASKS
        with tempfile.TemporaryDirectory() as folder:
            for name in ('coupled_assay_diagnosis', 'reactor_mixing_diagnosis'):
                lab = get_robot_free_plugin(name).create_lab(
                    seed=74, difficulty='L1', output_dir=Path(folder)/name)
                original = {tool['name']: tool for tool in TASKS[name].tools}
                adapted = {tool['name']: tool for tool in numeric_task(name, lab).tools}
                for tool_name in original.keys() & adapted.keys():
                    with self.subTest(task=name, tool=tool_name):
                        self.assertEqual(adapted[tool_name]['description'],
                                         original[tool_name]['description'])
                self.assertEqual(lab.transcript, [])

    def test_runner_discovers_registered_numeric_tasks(self):
        from phybench.robot_free.plugins import ROBOT_FREE_PLUGINS
        from phybench.studio.catalog import TASKS
        from tools.evaluation.formal_tasks import formal_task_ids
        self.assertEqual(set(TASK_IDS), set(formal_task_ids()) & set(TASKS) & set(ROBOT_FREE_PLUGINS))

    def test_string_numeric_schema_dispatch_and_notebook_roundtrip(self):
        """Exercise the actual numeric adapter without a model or privileged read API."""
        from phybench.studio.catalog import get_task_config
        from tools.evaluation.audit_identification_result_only import public_truth_answer
        with tempfile.TemporaryDirectory() as folder:
            for level in ('L1', 'L2', 'L3', 'L4'):
                lab = get_robot_free_plugin('string_resonance_identification').create_lab(
                    seed=3, difficulty=level, output_dir=Path(folder)/level)
                task = numeric_task(lab.task_id, lab)
                schemas = {t['name']: t['parameters'] for t in task.tools}
                self.assertEqual(set(schemas), set(public_tools(lab)))
                self.assertEqual(lab.transcript, [])
                visual_schemas = {t['name']: t['parameters'] for t in get_task_config(lab.task_id).tools}
                self.assertEqual(schemas['submit'], visual_schemas['submit'])
                def call(name, **kwargs):
                    result = dispatch(public_tools(lab), {'name': name, 'args': [], 'kwargs': kwargs})
                    self.assertTrue(result['success'], result)
                    return result['observation']
                call('state_hypothesis', statement='Independent acquisitions test repeatability.')
                call('set_frequency', hz=30.)
                observation = call('wait', seconds=2.)
                table = observation['acquisition_table']
                values = {name: [r['value'] for r in observation['readings'] if r['instrument'] == name]
                          for name in lab.measurement_units}
                for name, rows in values.items():
                    actual = table[name] if name.startswith('displacement') else [table[name]]
                    self.assertEqual(len(actual), len(rows))
                    for a, b in zip(actual, rows):
                        self.assertAlmostEqual(a, b, places=10)
                self.assertEqual(call('read_instruments')['acquisition_table'], table)
                call('submit', **public_truth_answer(lab))
                self.assertIn('response_model', lab.submitted_answer)
                self.assertIn('measurement_assessment', lab.submitted_answer)

    def test_acceptance_conditions_are_shared_by_tracks_without_seed_specific_advice(self):
        from phybench.studio.catalog import TASKS
        from phybench.tasks.gravity.contract import INSTRUMENT_READINGS
        with tempfile.TemporaryDirectory() as folder:
            for name, field, text in (('gravity', 'measurement_reporting', INSTRUMENT_READINGS),):
                public = []
                plugin = get_robot_free_plugin(name)
                for level in ('L1', 'L2', 'L3'):
                    for factory in (plugin.create_lab, plugin.create_visual_lab):
                        lab = factory(seed=17, difficulty=level, output_dir=Path(folder)/name/level/factory.__name__)
                        public.append(lab.help()['observation'][field])
                self.assertEqual(public, [text.strip()] * 6)
                if name=='gravity':
                    self.assertIn(text.strip(),lab.help()['observation']['acceptance']['instrument_semantics'])
                    self.assertNotIn(text,TASKS[name].task_prompt)
                else:
                    self.assertNotIn(text,TASKS[name].task_prompt)
                    self.assertIn(text,next(t for t in TASKS[name].tools if t['name']=='submit')['description'])

    def test_gravity_records_pair_the_sample_time_and_position(self):
        with tempfile.TemporaryDirectory() as folder:
            lab = get_robot_free_plugin('gravity').create_lab(seed=17, difficulty='L1', output_dir=folder)
            lab.state_hypothesis('Constant acceleration predicts a quadratic height trajectory.')
            lab.set_drop_height(1.5)
            lab.release_apple()
            observation = lab.read_trajectory()['observation']
            self.assertEqual(len(observation['t_s']), len(observation['height_m']))
            self.assertEqual(observation['height_m'][-1], 0)
            self.assertEqual(lab.displayed[-1]['height_m'], observation['height_m'][-1])
            self.assertEqual(lab.displayed[-1]['time_s'], observation['t_s'][-1])
            self.assertNotEqual(lab.displayed[-1]['height_m'], 1.5)

    def test_all_contracts_use_numeric_whitelist(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in TASK_IDS:
                lab = get_robot_free_plugin(name).create_lab(seed=0, difficulty='L1', output_dir=Path(folder)/name)
                task = numeric_task(name, lab)
                self.assertEqual({t['name'] for t in task.tools}, set(public_tools(lab)))
                self.assertNotIn('reference_measurements', {t['name'] for t in task.tools})
                self.assertEqual(lab.transcript, [])

    def test_raw_reading_contracts_disclose_ids_and_units(self):
        from phybench.core.observation_review import schema as review_schema
        with tempfile.TemporaryDirectory() as folder:
            for name in ('friction', 'collision_1d'):
                lab = get_robot_free_plugin(name).create_lab(seed=0, difficulty='L1', output_dir=Path(folder)/name)
                task = numeric_task(name, lab)
                submit = next(t for t in task.tools if t['name']=='submit')
                self.assertEqual(submit['parameters']['properties']['observation_review'], review_schema(name))
                self.assertIn('observation_review', submit['parameters']['required'])

    def test_stopped_model_is_invalid_and_keeps_audit(self):
        class Client:
            config = OpenAIConfig(base_url='https://example.invalid/v1', api_key='test',model_revision='test-snapshot')
            def create(self, history, **kwargs):
                self.last = history
                return {'model': self.config.model,'provider_model_revision':self.config.model_revision,'output': []}
        with tempfile.TemporaryDirectory() as folder:
            client = Client()
            result = run_one('circuit', seed=0, difficulty='L1', root=Path(folder), client=client)
            self.assertEqual(result['status'], 'invalid')
            self.assertEqual(result['execution_mode'], 'model-agent')
            self.assertNotIn('visual_retry_policy', result)
            saved = json.loads((Path(folder)/'circuit/agent_input.json').read_text(encoding='utf-8'))
            self.assertFalse(saved['images'])
            self.assertNotIn('review_visual_frames', {t['name'] for t in saved['function_schemas']})
            self.assertTrue((Path(folder)/'circuit/events.json').is_file())

    def test_run_one_writes_events_atomically_once(self):
        from unittest.mock import patch
        import tools.evaluation.run_numerical_model as runner

        class Client:
            config = OpenAIConfig(base_url='https://example.invalid/v1', api_key='test', model_revision='test-snapshot')

            def create(self, history, **kwargs):
                return {'model': self.config.model, 'provider_model_revision': self.config.model_revision, 'output': []}

        atomic_paths = []
        write_text_paths = []
        orig_atomic = runner.atomic_json
        orig_write_text = Path.write_text

        def spy_atomic(path, value, **kwargs):
            atomic_paths.append(Path(path).name)
            return orig_atomic(path, value, **kwargs)

        def spy_write_text(self, data, *args, **kwargs):
            write_text_paths.append(self.name)
            return orig_write_text(self, data, *args, **kwargs)

        with tempfile.TemporaryDirectory() as folder:
            with (
                patch.object(runner, 'atomic_json', side_effect=spy_atomic),
                patch.object(Path, 'write_text', spy_write_text),
            ):
                runner.run_one('circuit', seed=0, difficulty='L1', root=Path(folder), client=Client())
        self.assertEqual(atomic_paths.count('events.json'), 1)
        self.assertNotIn('events.json', write_text_paths)

    def test_main_returns_nonzero_on_infra_error_and_zero_on_completion(self):
        from unittest.mock import patch
        import tools.evaluation.run_numerical_model as runner

        with tempfile.TemporaryDirectory() as folder:
            cfg = Path(folder) / 'openai.env'
            cfg.write_text(
                'OPENAI_BASE_URL=https://example.invalid/v1\n'
                'OPENAI_API_KEY=test-key\n'
                'OPENAI_MODEL=gpt-5.6-sol\n'
                'OPENAI_MODEL_REVISION=rev-1\n',
                encoding='utf-8',
            )
            out_fail = Path(folder) / 'run-fail'
            with patch.object(runner, 'run_one', return_value={'status': 'infra_error', 'score': 0.0}):
                code = runner.main([
                    '--output', str(out_fail),
                    '--seed', '1000',
                    '--difficulty', 'L1',
                    '--task', 'circuit',
                    '--config', str(cfg),
                ])
            self.assertEqual(code, 2)

            out_ok = Path(folder) / 'run-ok'
            with patch.object(runner, 'run_one', return_value={'status': 'failed', 'score': 0.0}):
                code = runner.main([
                    '--output', str(out_ok),
                    '--seed', '1000',
                    '--difficulty', 'L1',
                    '--task', 'circuit',
                    '--config', str(cfg),
                ])
            self.assertEqual(code, 0)

    def test_transient_transport_retries_and_creates_attempt_dirs_without_crashing_batch(self):
        from unittest.mock import patch
        import tools.evaluation.run_numerical_model as runner

        with tempfile.TemporaryDirectory() as folder:
            cfg = Path(folder) / 'openai.env'
            cfg.write_text(
                'OPENAI_BASE_URL=https://example.invalid/v1\n'
                'OPENAI_API_KEY=test-key\n'
                'OPENAI_MODEL=gpt-5.6-sol\n'
                'OPENAI_MODEL_REVISION=rev-1\n',
                encoding='utf-8',
            )
            out = Path(folder) / 'batch'
            calls = {'circuit': 0, 'gravity': 0}

            def fake_run_one(task_id, *, seed, difficulty, root, client, require_model_revision=True, output_dir=None):
                calls[task_id] += 1
                if task_id == 'gravity' and calls[task_id] == 1:
                    raise RuntimeError('Responses API HTTP 503: upstream unavailable')
                return {'task': task_id, 'status': 'passed', 'valid': True, 'passed': True, 'score': 1.0}

            with patch.object(runner, 'run_one', side_effect=fake_run_one):
                code = runner.main([
                    '--output', str(out),
                    '--seed', '1000',
                    '--difficulty', 'L1',
                    '--task', 'circuit',
                    '--task', 'gravity',
                    '--config', str(cfg),
                    '--retry-delay', '0',
                ])
            self.assertEqual(code, 0)
            self.assertEqual(calls, {'circuit': 1, 'gravity': 2})
            self.assertTrue((out / 'gravity' / 'attempt-000001' / 'summary.json').is_file())
            self.assertTrue((out / 'gravity' / 'attempt-000002' / 'summary.json').is_file())
            summary = json.loads((out / 'summary.json').read_text(encoding='utf-8'))
            self.assertTrue(summary['complete'])
            self.assertEqual(summary['passed_count'], 2)

    def test_resume_skips_completed_tasks_and_runs_remaining(self):
        from unittest.mock import patch
        import tools.evaluation.run_numerical_model as runner

        with tempfile.TemporaryDirectory() as folder:
            cfg = Path(folder) / 'openai.env'
            cfg.write_text(
                'OPENAI_BASE_URL=https://example.invalid/v1\n'
                'OPENAI_API_KEY=test-key\n'
                'OPENAI_MODEL=gpt-5.6-sol\n'
                'OPENAI_MODEL_REVISION=rev-1\n',
                encoding='utf-8',
            )
            out = Path(folder) / 'batch'
            calls = []

            def fake_run_one_interrupt(task_id, *, seed, difficulty, root, client, require_model_revision=True, output_dir=None):
                calls.append(task_id)
                if task_id == 'gravity':
                    raise KeyboardInterrupt('simulated interrupt')
                return {'task': task_id, 'status': 'passed', 'valid': True, 'passed': True, 'score': 1.0}

            with patch.object(runner, 'run_one', side_effect=fake_run_one_interrupt):
                with self.assertRaises(KeyboardInterrupt):
                    runner.main([
                        '--output', str(out),
                        '--seed', '1000',
                        '--difficulty', 'L1',
                        '--task', 'circuit',
                        '--task', 'gravity',
                        '--config', str(cfg),
                        '--retry-delay', '0',
                    ])
            self.assertEqual(calls, ['circuit', 'gravity'])

            calls.clear()
            def fake_run_one_resume(task_id, *, seed, difficulty, root, client, require_model_revision=True, output_dir=None):
                calls.append(task_id)
                return {'task': task_id, 'status': 'passed', 'valid': True, 'passed': True, 'score': 1.0}

            with patch.object(runner, 'run_one', side_effect=fake_run_one_resume):
                code = runner.main([
                    '--output', str(out),
                    '--seed', '1000',
                    '--difficulty', 'L1',
                    '--task', 'circuit',
                    '--task', 'gravity',
                    '--config', str(cfg),
                    '--resume',
                    '--retry-delay', '0',
                ])
            self.assertEqual(code, 0)
            self.assertEqual(calls, ['gravity'])

    def test_client_factory_supports_anthropic_and_openai_configs(self):
        import os
        from unittest.mock import patch
        from phybench.agent.anthropic_messages import AnthropicMessagesClient
        from phybench.agent.factory import build_model_client_from_env
        from phybench.agent.openai_responses import ResponsesHTTPClient

        with tempfile.TemporaryDirectory() as folder:
            anthropic_cfg = Path(folder) / 'anthropic.env'
            anthropic_cfg.write_text(
                'ANTHROPIC_BASE_URL=https://anthropic.invalid\n'
                'ANTHROPIC_API_KEY=sk-ant\n'
                'ANTHROPIC_MODEL=claude-fable-5\n'
                'ANTHROPIC_MODEL_REVISION=rev-ant\n',
                encoding='utf-8',
            )
            with patch.dict(os.environ, {'PHYBENCH_ANTHROPIC_CONFIG': str(anthropic_cfg)}, clear=True):
                client = build_model_client_from_env(provider='anthropic')
            self.assertIsInstance(client, AnthropicMessagesClient)
            self.assertEqual(client.config.model, 'claude-fable-5')

            openai_cfg = Path(folder) / 'openai.env'
            openai_cfg.write_text(
                'OPENAI_BASE_URL=https://openai.invalid/v1\n'
                'OPENAI_API_KEY=sk-oai\n'
                'OPENAI_MODEL=gpt-5.6-sol\n',
                encoding='utf-8',
            )
            with patch.dict(os.environ, {'PHYBENCH_OPENAI_CONFIG': str(openai_cfg)}, clear=True):
                client = build_model_client_from_env(provider='openai')
            self.assertIsInstance(client, ResponsesHTTPClient)
            self.assertEqual(client.config.model, 'gpt-5.6-sol')

    def test_resume_rejects_changed_model_settings_or_task_contract(self):
        from unittest.mock import patch
        import tools.evaluation.run_numerical_model as runner

        with tempfile.TemporaryDirectory() as folder:
            cfg = Path(folder) / 'openai.env'
            cfg.write_text(
                'OPENAI_BASE_URL=https://example.invalid/v1\n'
                'OPENAI_API_KEY=test-key\n'
                'OPENAI_MODEL=gpt-5.6-sol\n'
                'OPENAI_MODEL_REVISION=rev-1\n',
                encoding='utf-8',
            )
            out = Path(folder) / 'batch'
            with patch.object(runner, 'run_one', return_value={'task': 'circuit', 'status': 'passed', 'valid': True, 'passed': True, 'score': 1.0}):
                code = runner.main([
                    '--output', str(out), '--seed', '1000', '--difficulty', 'L1',
                    '--task', 'circuit', '--config', str(cfg),
                ])
            self.assertEqual(code, 0)

            cfg.write_text(
                'OPENAI_BASE_URL=https://example.invalid/v1\n'
                'OPENAI_API_KEY=test-key\n'
                'OPENAI_MODEL=gpt-5.6-sol\n'
                'OPENAI_MODEL_REVISION=rev-1\n'
                'OPENAI_MAX_OUTPUT_TOKENS=16384\n',
                encoding='utf-8',
            )
            with self.assertRaisesRegex(RuntimeError, 'Resume configuration mismatch: model_settings'):
                runner.main([
                    '--output', str(out), '--seed', '1000', '--difficulty', 'L1',
                    '--task', 'circuit', '--config', str(cfg), '--resume',
                ])

    def test_provenance_normalizes_crlf_and_lf_to_identical_sha256(self):
        from phybench.core.provenance import tree_digest

        with tempfile.TemporaryDirectory() as folder:
            lf_dir = Path(folder) / 'lf'
            crlf_dir = Path(folder) / 'crlf'
            lf_dir.mkdir()
            crlf_dir.mkdir()
            (lf_dir / 'sample.py').write_bytes(b'def f():\n    return 1\n')
            (crlf_dir / 'sample.py').write_bytes(b'def f():\r\n    return 1\r\n')
            self.assertEqual(tree_digest(lf_dir), tree_digest(crlf_dir))
