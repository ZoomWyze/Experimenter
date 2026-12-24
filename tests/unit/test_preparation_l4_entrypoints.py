"""Exercise L4 orchestration without a provider, GPU or scene service."""
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

TASKS = ('protein_working_solution_prep', 'spectral_mixture_prep')


class PreparationL4EntrypointTests(unittest.TestCase):
    def test_registered_runner_saves_l4_result_and_dashboard(self):
        from phybench.robot_free.runner import run_episode
        for task in TASKS:
            with self.subTest(task=task), tempfile.TemporaryDirectory() as directory:
                out = Path(directory)
                with contextlib.redirect_stdout(io.StringIO()):
                    result = run_episode(task_id=task, seed=31, difficulty='L4', output_dir=out)
                self.assertTrue(result['passed'], result['reason'])
                self.assertEqual(result['difficulty'], 'L4')
                self.assertIsNone(result['outcome']['evidence_sufficient'])
                self.assertEqual(result['evaluation_protocol'], 'scientific-result-only-v1')
                for file in ('result.json', 'full_result.json', 'transcript.jsonl', 'dashboard.html'):
                    self.assertTrue((out/file).is_file(), file)
                saved = json.loads((out/'result.json').read_text())
                self.assertTrue(saved['outcome']['complete_task_success'])

    def test_studio_selection_constructs_l4_visual_lab_and_keeps_model_contract_blind(self):
        with patch.dict(os.environ, {'PHYBENCH_STUDIO_ACCESS_TOKEN': 'local-test-'+'x'*32}):
            from phybench.studio import server
        # Use the real session construction, catalog validation, visual factory,
        # journal, agent contract and frozen verifier. Only external scene access
        # is stubbed; the client cannot perform a model request.
        manager = server.SessionManager.__new__(server.SessionManager)
        manager.sessions, manager.lock = {}, threading.RLock()
        manager.client = SimpleNamespace(config=SimpleNamespace(model='offline-test', max_model_images=0))
        manager.base_config = manager.client.config
        manager.allowed_models = ('offline-test',)
        with tempfile.TemporaryDirectory() as directory, patch.object(server, 'RUN_ROOT', Path(directory)), \
                patch.object(server, '_recover_stale_scene'), patch.object(server.Session, 'switch_scene'):
            for task in TASKS:
                sessions = [manager.create(task, 31, level, session_mode='interactive') for level in ('L3', 'L4')]
                ideal, disturbed = sessions
                self.assertEqual(disturbed.benchmark_difficulty, 'L4')
                self.assertEqual(disturbed.lab.difficulty, 'L4')
                self.assertTrue(disturbed.lab.visual_only)
                self.assertEqual(ideal.agent.request_contract(), disturbed.agent.request_contract())
                self.assertNotIn('L4', json.dumps(disturbed.agent.request_contract()))
                self.assertEqual([r['id'] for r in server.get_task_config(task).public()['difficulties']],
                                 ['L1', 'L2', 'L3', 'L4'])
