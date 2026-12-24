"""Replay a private baseline against a candidate checkout and report differences."""
from __future__ import annotations

import argparse
import copy
import json
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

from phybench.robot_free.isolation import dispatch, public_tools
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import get_task_config
from tools.evaluation.refactor_behavior_baseline import (
    RESULT_FIELDS, answer_variants, result_fields, stable_sources, cache_pure_functions, cache_program_results,
    json_value,
)
from tools.evaluation.run_numerical_model import numeric_task


def normalized(value):
    return json.loads(json.dumps(value, ensure_ascii=False, default=json_value, allow_nan=False))


def compare(row):
    task, track = row['task'], row['track']
    plugin = get_robot_free_plugin(task)
    factory = plugin.create_lab if track == 'cli' else plugin.create_visual_lab
    differences = []
    with patch('secrets.token_hex', return_value='0123456789abcdef'), \
         patch('uuid.uuid4', return_value=uuid.UUID('01234567-89ab-cdef-0123-456789abcdef')), \
         tempfile.TemporaryDirectory() as directory:
        lab = factory(seed=row['seed'], difficulty=row['level'], output_dir=directory)
        studio = get_task_config(task)
        numeric = numeric_task(task, lab) if track == 'cli' else None
        tool_methods = public_tools(lab)
        public = {'help': dispatch(tool_methods, {'name': 'help', 'args': [], 'kwargs': {}}),
                  'task_prompt': numeric.task_prompt if numeric else studio.task_prompt,
                  'tools': list(numeric.tools if numeric else studio.tools)}
        if normalized(public) != row['public']:
            differences.append('public')
        calls = [item for item in row['transcript'] if item.get('type') == 'tool_call']
        # The first help call is reproduced above.
        for call in calls[1:]:
            if call['name'] == 'submit':
                submitted = copy.deepcopy(row.get('public_submission'))
                if submitted is None:
                    # Compatibility for baselines recorded before the public
                    # submission was included in the private transcript.
                    schema = next(tool for tool in studio.tools if tool['name'] == 'submit')['parameters']
                    submitted = {key: copy.deepcopy(value) for key, value in row['answer'].items()
                                 if key in schema['properties']}
                    report = row['answer']['measurement_assessment']
                    submitted['observation_review'] = {
                        'status': 'questioned' if report['anomaly_detected'] else 'consistent',
                        'readings': copy.deepcopy(report['affected_readings'])}
                submitted.pop('decision_summary', None)
                reply = dispatch(public_tools(lab), {'name': 'submit', 'args': [], 'kwargs': submitted})
                if not reply.get('success'):
                    differences.append('submission_rejected')
                    break
                if normalized(lab.submitted_answer) != row['answer']:
                    differences.append('submitted_answer')
            else:
                method = getattr(lab, call['name'])
                # CPU visual baselines may record calls made through an
                # explicit display oracle. Replay that same developer-only
                # path even if the underlying method name appears in help.
                if track == 'visual':
                    oracle_names = ['privileged_' + call['name']]
                    if call['name'].startswith('read_'):
                        oracle_names.append('privileged_' + call['name'][5:])
                    for oracle in oracle_names:
                        candidate_method = getattr(lab, oracle, None)
                        if callable(candidate_method):
                            method = candidate_method
                            break
                method(**call['arguments'])
        answer = copy.deepcopy(row['answer'])
        variants = row.get('variants') or answer_variants(answer, task)
        missing = set(row['results']) - set(variants) - {'zero_sampling', 'over_budget'}
        if missing:
            differences.append('unreplayable_variants:' + ','.join(sorted(missing)))
        for name, candidate in variants.items():
            if name not in row['results']:
                continue
            result = plugin.evaluate_episode(lab, candidate)
            actual = {key: result.get(key) for key in RESULT_FIELDS}
            if normalized(actual) != row['results'][name]:
                observed = normalized(actual)
                changed = [key for key in RESULT_FIELDS if observed[key] != row['results'][name][key]]
                differences.append(name + ':' + ','.join(changed))
        if 'zero_sampling' in row['results']:
            empty = factory(seed=row['seed'], difficulty=row['level'], output_dir=directory)
            empty_answer = copy.deepcopy(answer)
            empty_answer['measurement_assessment'] = {'anomaly_detected': False, 'affected_readings': []}
            if normalized(result_fields(plugin.evaluate_episode(empty, empty_answer))) != row['results']['zero_sampling']:
                differences.append('zero_sampling')
        if 'over_budget' in row['results']:
            lab._transcript.extend({'type': 'tool_call', 'name': 'help', 'arguments': {}}
                                   for _ in range(201))
            if normalized(result_fields(plugin.evaluate_episode(lab, answer))) != row['results']['over_budget']:
                differences.append('over_budget')
    return differences


def baseline_problems(row):
    results = row['results']
    problems = []
    expected = {'reference': 'passed', 'missing_review': 'invalid',
                'malformed_review': 'invalid', 'wrong_review': 'failed',
                'over_budget': 'failed',
                'boundary_inside': 'passed', 'boundary_outside': 'failed'}
    for name, status in expected.items():
        if name in results and results[name]['status'] != status:
            problems.append('baseline_' + name)
    if 'wrong_model' in results and results['wrong_model']['status'] not in ('failed', 'invalid'):
        problems.append('baseline_wrong_model')
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('--cache-pure', action='append', default=[], metavar='MODULE:FUNCTION')
    parser.add_argument('--cache-program', action='store_true')
    parser.add_argument('--allow-baseline-failures', action='store_true',
                        help='Report existing baseline failures without treating them as migration differences')
    args = parser.parse_args()
    with stable_sources(), cache_pure_functions(args.cache_pure), cache_program_results(args.cache_program):
        return compare_all(args.baseline, allow_baseline_failures=args.allow_baseline_failures)


def compare_all(baseline, *, allow_baseline_failures=False):
    failed = 0
    baseline_failed = 0
    count = 0
    with baseline.open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            count += 1
            try:
                problems = baseline_problems(row) if 'error' not in row else ['baseline_error']
                baseline_failed += bool(problems)
                differences = compare(row) if 'error' not in row else ['baseline_error']
                if not allow_baseline_failures:
                    differences = problems + differences
            except Exception as exc:
                differences = [f'replay_error: {type(exc).__name__}']
            if differences:
                failed += 1
                print(row['task'], row['seed'], row['level'], row['track'], ', '.join(differences), flush=True)
            if count % 20 == 0:
                print(f'Compared {count} cases; {failed} differ so far', flush=True)
    print(f'Compared {count} cases; {failed} differ; {baseline_failed} baseline cases fail expectations', flush=True)
    return int(failed != 0 or count == 0)


if __name__ == '__main__':
    raise SystemExit(main())
