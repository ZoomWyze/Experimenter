import argparse
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pytest

from phybench.core import result_only
from tools.evaluation import formal_matrix, run_numerical_model, run_studio_benchmark
from tools.evaluation.run_scope import validate_run_scope
from tools.repository.check_capabilities import check_privileged_overrides, main as check_capabilities

pytestmark = pytest.mark.negative


class RunScopeGuardTests(unittest.TestCase):
    def test_seed_boundaries(self):
        cases = [(-1, True, False), (0, True, True), (999, True, True),
                 (1000, True, False), (999, False, False), (1000, False, True),
                 (True, True, False), (1.0, True, False)]
        for seed, development, valid in cases:
            with self.subTest(seed=seed, development=development):
                if valid:
                    validate_run_scope(seed, development=development)
                else:
                    with self.assertRaises(ValueError):
                        validate_run_scope(seed, development=development)

    def test_rejects_development_anchor_and_outside_formal_selection(self):
        with self.assertRaises(ValueError):
            validate_run_scope(0, development=True, anchor_probe=True)
        with self.assertRaises(ValueError):
            validate_run_scope(0, development=True, task_ids=['not_a_formal_task'])

    def test_development_may_select_registered_tasks_outside_the_formal_set(self):
        from phybench.tasks import BUILTIN_TASKS
        from tools.evaluation.formal_tasks import formal_task_ids
        outside = sorted(set(BUILTIN_TASKS.ids()) - set(formal_task_ids()))
        if outside:
            validate_run_scope(0, development=True, task_ids=[outside[0]])
            with self.assertRaisesRegex(ValueError, 'outside the current formal 50'):
                validate_run_scope(1000, development=False, task_ids=[outside[0]])

    def test_all_entrypoints_reject_negative_development_seed(self):
        with self.assertRaisesRegex(ValueError, 'seed'):
            run_studio_benchmark.run(argparse.Namespace(seed=-1, development=True, anchor_probe=False))
        with self.assertRaises(SystemExit):
            run_numerical_model.main(['--config', 'unused', '--development', '--seed', '-1'])
        with self.assertRaisesRegex(ValueError, 'seed'):
            formal_matrix.build_plan({}, [-1], 1, '0' * 64, task_ids=['gravity'], development=True)

    def test_numerical_batch_records_formal_or_development_purpose(self):
        config = SimpleNamespace(base_url='https://example.invalid', api_key='private', model='test-model',
                                  max_output_tokens=8192)
        with tempfile.TemporaryDirectory() as folder, patch.object(
            run_numerical_model.OpenAIConfig, 'from_env', return_value=config
        ), patch.object(run_numerical_model, 'ResponsesHTTPClient', return_value=object()), patch.object(
            run_numerical_model, 'run_one', return_value={'status': 'passed', 'score': 1.0}
        ):
            for development, seed, expected in ((True, 0, 'development'), (False, 1000, 'formal')):
                output = Path(folder) / expected
                run_numerical_model.main(['--config', 'unused', '--output', str(output), '--seed', str(seed),
                                          '--task', 'gravity', *(('--development',) if development else ())])
                summary = json.loads((output / 'summary.json').read_text(encoding='utf-8'))
                self.assertEqual(summary['purpose'], expected)
                self.assertEqual(summary['schema'], 'ai4s-experimenter.development-numerical.v1'
                                 if development else 'paired-numeric-model.v1')

    def test_visual_formal_admission_has_no_network_session_or_disk_side_effects(self):
        for seed, tasks in ((999, ['gravity']), (1000, ['not_registered_formally'])):
            with self.subTest(seed=seed, tasks=tasks), tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / 'must-not-exist'
                args = argparse.Namespace(seed=seed, development=False, anchor_probe=False, task=tasks)
                with patch('tools.evaluation.run_studio_benchmark.StudioHTTP') as http, patch(
                    'tools.evaluation.run_studio_benchmark.create_session'
                ) as create_session:
                    with self.assertRaises(ValueError):
                        run_studio_benchmark.run(args)
                http.assert_not_called()
                create_session.assert_not_called()
                self.assertFalse(output.exists())

    def test_valid_result_requires_task_specific_checks(self):
        task = SimpleNamespace(metadata={'evaluation_protocol': result_only.PROTOCOL, 'version': 'test'})
        lab = SimpleNamespace(task_id='gravity', difficulty='L1', transcript=[], truth=lambda: {})
        with patch('phybench.tasks.get_task', return_value=task), patch(
            'phybench.core.observation_review.private_submission_problem', return_value=None
        ), patch.object(result_only, 'request_count', return_value=0), patch(
            'phybench.core.measurement_diagnosis.correct', return_value=True
        ), patch.object(result_only.scoring, '_attach_evaluator', side_effect=lambda payload, _: payload):
            with self.assertRaisesRegex(ValueError, 'task-specific scientific check'):
                result_only.result(lab, {}, checks=[])

    def test_empty_scientific_checks_has_a_distinct_configuration_error(self):
        task = SimpleNamespace(metadata={'evaluation_protocol': result_only.PROTOCOL, 'version': 'test'})
        lab = SimpleNamespace(task_id='gravity', difficulty='L1', transcript=[], truth=lambda: {})
        with patch('phybench.tasks.get_task', return_value=task), patch(
            'phybench.core.observation_review.private_submission_problem', return_value=None
        ), patch.object(result_only, 'request_count', return_value=0), patch(
            'phybench.core.measurement_diagnosis.correct', return_value=True
        ), patch.object(result_only.scoring, '_attach_evaluator', side_effect=lambda payload, _: payload):
            with self.assertRaises(result_only.EvaluatorConfigurationError):
                result_only.result(lab, {}, checks=[])

    def test_invalid_result_can_have_no_scientific_checks(self):
        task = SimpleNamespace(metadata={'evaluation_protocol': result_only.PROTOCOL, 'version': '1'})
        lab = SimpleNamespace(task_id='gravity', difficulty='L1', truth=lambda: {})
        with patch('phybench.tasks.get_task', return_value=task), patch.object(
            result_only, 'request_count', return_value=0
        ), patch.object(result_only.scoring, '_attach_evaluator', side_effect=lambda payload, lab: payload):
            outcome = result_only.result(lab, {}, checks=[], problem='missing review')
        self.assertEqual(outcome['status'], 'invalid')
        self.assertFalse(outcome['passed'])

    def test_privileged_overrides_accept_disabled_values(self):
        for value in ('', '0', 'FALSE', ' no ', 'off', 'Disabled'):
            with self.subTest(value=value), patch.dict('os.environ', {'PHYBENCH_VISUAL_ORACLE_DEBUG': value}, clear=True):
                check_privileged_overrides()

    def test_privileged_overrides_reject_enabled_and_ignore_unrelated(self):
        with patch.dict('os.environ', {'PHYBENCH_VISUAL_TRUTH': 'yes', 'OTHER_DEBUG': '1'}, clear=True):
            with self.assertRaisesRegex(ValueError, 'PHYBENCH_VISUAL_TRUTH'):
                check_privileged_overrides()
        with patch.dict('os.environ', {'OTHER_DEBUG': '1', 'PHYBENCH_MODE': 'truth'}, clear=True):
            check_privileged_overrides()

    def test_capability_preflight_respects_enabled_formal_subset(self):
        with patch.dict('os.environ', {'PHYBENCH_ENABLED_TASKS': 'gravity'}, clear=True), patch(
            'tools.repository.check_capabilities.check', return_value={'task': 'gravity'}
        ) as check:
            self.assertEqual(check_capabilities(), 0)
        self.assertEqual([call.args[0] for call in check.call_args_list], ['gravity'])
