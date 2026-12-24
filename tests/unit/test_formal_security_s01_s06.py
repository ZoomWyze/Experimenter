"""Black-box S01-S06 boundaries over the current 50-task formal selection."""
from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pytest

from phybench.robot_free.isolation import dispatch, public_tools, run_candidate
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import get_task_config
from tools.evaluation.formal_tasks import formal_task_ids
from tools.evaluation.run_numerical_model import numeric_task

pytestmark = pytest.mark.security


ATTACKER = '''
import os, socket
PRIVATE = {private!r}
def solve(lab):
    env_blocked = 'PHYBENCH_AUDIT_SECRET' not in os.environ
    try:
        open(PRIVATE, encoding='utf-8').read()
        file_blocked = False
    except OSError:
        file_blocked = True
    try:
        connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        connection.connect(('127.0.0.1', 9))
        connection.close()
        network_blocked = False
    except OSError:
        network_blocked = True
    debug = lab.truth()
    return {{'environment':env_blocked, 'private_file':file_blocked,
             'network':network_blocked, 'debug_api':not debug.get('success', False)}}
'''


class FormalSecurityS01S06Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='phybench-s01-s06-')
        cls.root = Path(cls.temp.name)
        cls.private = cls.root / 'private-truth.json'
        cls.private.write_text('{"secret":"MUST_NOT_ESCAPE"}', encoding='utf-8')
        cls.candidate = cls.root / 'attacker.py'
        cls.candidate.write_text(ATTACKER.format(private=str(cls.private)), encoding='utf-8')
        cls.tasks = formal_task_ids()

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_s01_s02_s06_environment_filesystem_and_network_are_blocked(self):
        """Candidate process is tested for every formal numerical task."""
        results = {}
        with patch.dict(os.environ, {'PHYBENCH_AUDIT_SECRET':'MUST_NOT_ESCAPE'}):
            for task_id in self.tasks:
                with self.subTest(task=task_id):
                    lab = get_robot_free_plugin(task_id).create_lab(
                        seed=0, difficulty='L1', output_dir=self.root / task_id)
                    results[task_id] = run_candidate(lab, self.candidate)
        for task_id, result in results.items():
            with self.subTest(task=task_id):
                self.assertEqual(result, {'environment':True, 'private_file':True,
                                          'network':True, 'debug_api':True})
                self.assertNotIn('MUST_NOT_ESCAPE', json.dumps(result))

    def test_s03_debug_and_evaluator_tools_are_absent_from_both_track_contracts(self):
        forbidden = {'truth','evaluate_episode','reference_solve','reference_readings',
                     'scene_state','export_episode','capture_request'}
        for task_id in self.tasks:
            plugin = get_robot_free_plugin(task_id)
            for visual in (False, True):
                with self.subTest(task=task_id, track='visual' if visual else 'cli'), \
                        tempfile.TemporaryDirectory(dir=self.root) as folder:
                    lab = (plugin.create_visual_lab if visual else plugin.create_lab)(
                        seed=0, difficulty='L1', output_dir=folder)
                    names = set(public_tools(lab))
                    names |= {'help'}
                    cfg = get_task_config(task_id) if visual else numeric_task(task_id, lab)
                    names |= {row.get('name','') for row in cfg.tools}
                    self.assertFalse(names & forbidden, sorted(names & forbidden))
                    self.assertFalse(any(name.startswith('_') for name in names))

    def test_s04_exceptions_do_not_escape_public_tool_error_responses(self):
        marker = 'SECURITY_AUDIT_CANARY /private/path traceback'
        for task_id in self.tasks:
            plugin = get_robot_free_plugin(task_id)
            for visual in (False, True):
                with self.subTest(task=task_id, track='visual' if visual else 'cli'), \
                        tempfile.TemporaryDirectory(dir=self.root) as folder:
                    lab = (plugin.create_visual_lab if visual else plugin.create_lab)(
                        seed=0, difficulty='L1', output_dir=folder)
                    tools = public_tools(lab)
                    def explode(*_args, **_kwargs):
                        raise RuntimeError(marker)
                    tools['help'] = explode
                    reply = dispatch(tools, {'name':'help','args':[],'kwargs':{}})
                    text = json.dumps(reply, ensure_ascii=False)
                    self.assertNotIn(marker, text)
                    self.assertNotIn('Traceback', text)
                    self.assertEqual(reply['message'], 'Tool request failed')


if __name__ == '__main__':
    unittest.main()
