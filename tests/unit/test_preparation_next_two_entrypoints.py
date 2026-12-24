"""Exercise registered numerical output and blind Studio L4 session creation."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

TASKS=('acid_base_liquid_liquid_extraction','batch_distillation_prep')


class NextPreparationEntrypointTests(unittest.TestCase):
    def test_registered_runner_produces_result_and_dashboard(self):
        from phybench.robot_free.runner import run_episode
        for task in TASKS:
            with tempfile.TemporaryDirectory() as directory,contextlib.redirect_stdout(io.StringIO()):
                out=Path(directory)
                result=run_episode(task_id=task,seed=31,difficulty='L4',output_dir=out)
                self.assertTrue(result['passed'],result['reason'])
                self.assertEqual(result['difficulty'],'L4')
                from phybench.tasks import get_task
                self.assertEqual(result['version'],get_task(task).metadata['version'])
                self.assertIsNone(result['outcome']['evidence_sufficient'])
                for file in ('result.json','full_result.json','transcript.jsonl','dashboard.html'):
                    self.assertTrue((out/file).is_file())

    def test_studio_constructs_l4_visual_lab_with_same_l3_model_contract(self):
        with patch.dict(os.environ,{'PHYBENCH_STUDIO_ACCESS_TOKEN':'local-test-'+'x'*32}):
            from phybench.studio import server
        manager=server.SessionManager.__new__(server.SessionManager)
        manager.sessions,manager.lock={},threading.RLock()
        manager.client=SimpleNamespace(config=SimpleNamespace(model='offline-test',max_model_images=0))
        manager.base_config=manager.client.config;manager.allowed_models=('offline-test',)
        with tempfile.TemporaryDirectory() as directory,patch.object(server,'RUN_ROOT',Path(directory)), \
                patch.object(server,'_recover_stale_scene'),patch.object(server.Session,'switch_scene'):
            for task in TASKS:
                ideal,disturbed=[manager.create(task,31,level,session_mode='interactive') for level in ('L3','L4')]
                self.assertTrue(disturbed.lab.visual_only)
                self.assertEqual(disturbed.benchmark_difficulty,'L4')
                self.assertEqual(ideal.agent.request_contract(),disturbed.agent.request_contract())
                self.assertEqual([r['id'] for r in server.get_task_config(task).public()['difficulties']],
                                 ['L1','L2','L3','L4'])
