"""Record adjacent public-control outcomes for a private refactor baseline.

The supplied control grid must be a public apparatus grid. Baselines and output
contain private evaluation details and belong in a development run archive.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

from phybench.robot_free.isolation import dispatch, public_tools
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.studio.catalog import get_task_config
from tools.evaluation.refactor_behavior_baseline import (
    cache_program_results, cache_pure_functions, json_value, result_fields, stable_sources,
)


def submission_for(row, studio):
    submitted = copy.deepcopy(row.get('public_submission'))
    if submitted is None:
        schema = next(tool for tool in studio.tools if tool['name'] == 'submit')['parameters']
        submitted = {key: copy.deepcopy(value) for key, value in row['answer'].items()
                     if key in schema['properties']}
        review = row['answer']['measurement_assessment']
        submitted['observation_review'] = {
            'status': 'questioned' if review['anomaly_detected'] else 'consistent',
            'readings': copy.deepcopy(review['affected_readings'])}
    submitted.pop('decision_summary', None)
    return submitted


def replay(row, args, value):
    plugin = get_robot_free_plugin(row['task'])
    factory = plugin.create_lab if row['track'] == 'cli' else plugin.create_visual_lab
    with patch('secrets.token_hex', return_value='0123456789abcdef'), \
         patch('uuid.uuid4', return_value=uuid.UUID('01234567-89ab-cdef-0123-456789abcdef')), \
         tempfile.TemporaryDirectory() as directory:
        lab = factory(seed=row['seed'], difficulty=row['level'], output_dir=directory)
        studio = get_task_config(row['task'])
        dispatch(public_tools(lab), {'name': 'help', 'args': [], 'kwargs': {}})
        calls = [call for call in row['transcript'] if call.get('type') == 'tool_call']
        occurrence = 0
        submitted = submission_for(row, studio)
        for call in calls[1:]:
            name, arguments = call['name'], copy.deepcopy(call['arguments'])
            if name == args.control:
                if occurrence >= args.start:
                    arguments[args.argument] = value
                occurrence += 1
            if name == 'submit':
                reply = dispatch(public_tools(lab), {'name': 'submit', 'args': [], 'kwargs': submitted})
            else:
                reply = getattr(lab, name)(**arguments)
            if not reply.get('success'):
                raise ValueError('An operation in the recorded control scenario was rejected')
        if occurrence <= args.start or lab.submitted_answer is None:
            raise ValueError('The recorded scenario does not contain the selected control and submission')
        answer = copy.deepcopy(lab.submitted_answer)
        result = result_fields(plugin.evaluate_episode(lab, answer))
        if not result['valid']:
            raise ValueError('The control scenario produced an invalid submission')
        return answer, result, copy.deepcopy(lab.transcript), submitted


def boundary_rows(row, args):
    calls = [call for call in row['transcript']
             if call.get('type') == 'tool_call' and call.get('name') == args.control]
    values = [float(call['arguments'][args.argument]) for call in calls[args.start:]]
    if not values or any(value != values[0] for value in values):
        raise ValueError('Selected reference controls must share one starting value')
    count = round((values[0] - args.minimum) / args.step)
    if count <= 0 or not math.isclose(args.minimum + count * args.step, values[0], abs_tol=1e-8):
        raise ValueError('The reference control is outside the declared grid')

    def sample(index):
        return replay(row, args, round(args.minimum + index * args.step, 10))

    low, high = 0, count
    if sample(low)[1]['passed'] or not sample(high)[1]['passed']:
        raise ValueError('The public control grid did not bracket a passing and failing outcome')
    while high - low > 1:
        middle = (low + high) // 2
        if sample(middle)[1]['passed']:
            high = middle
        else:
            low = middle
    output = []
    for name, index in (('boundary_outside', low), ('boundary_inside', high)):
        answer, result, transcript, submitted = sample(index)
        output.append({'task': row['task'], 'seed': row['seed'], 'level': row['level'],
                       'track': row['track'], 'public': row['public'], 'answer': answer,
                       'public_submission': submitted, 'transcript': transcript,
                       'variants': {name: answer}, 'results': {name: result}})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('--task', required=True)
    parser.add_argument('--control', required=True)
    parser.add_argument('--argument', required=True)
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--minimum', type=float, required=True)
    parser.add_argument('--step', type=float, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cache-pure', action='append', default=[])
    parser.add_argument('--cache-program', action='store_true')
    args = parser.parse_args()
    if args.start < 0 or not math.isfinite(args.minimum) or not math.isfinite(args.step) or args.step <= 0:
        parser.error('Invalid public control grid')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    failures = 0
    with stable_sources(), cache_pure_functions(args.cache_pure), cache_program_results(args.cache_program), \
         args.baseline.open(encoding='utf-8') as source, args.output.open('x', encoding='utf-8') as target:
        for line in source:
            row = json.loads(line)
            if row['task'] != args.task:
                continue
            try:
                entries = boundary_rows(row, args)
            except (KeyError, TypeError, ValueError, AttributeError) as exc:
                failures += 1
                entries = [{'task': row['task'], 'seed': row['seed'], 'level': row['level'],
                            'track': row['track'], 'error': type(exc).__name__}]
            for entry in entries:
                target.write(json.dumps(entry, ensure_ascii=False, default=json_value, allow_nan=False) + '\n')
            target.flush()
            print(row['task'], row['seed'], row['level'], 'ERROR' if 'error' in entries[0] else 'recorded', flush=True)
    return int(failures != 0)


if __name__ == '__main__':
    raise SystemExit(main())
