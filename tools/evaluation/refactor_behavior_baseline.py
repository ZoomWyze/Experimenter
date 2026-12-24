"""Record developer-only behavior for incremental plugin migration comparisons.

Run numerical cases in WSL. Visual evaluation must run on the designated server.
The output contains private answers and evaluator diagnostics; never expose it to a model.
"""
from __future__ import annotations

import argparse
import copy
from collections import OrderedDict
from contextlib import ExitStack, contextmanager
from functools import lru_cache
import importlib
import json
import math
import tempfile
import traceback
import uuid
from pathlib import Path
from unittest.mock import patch

from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.robot_free.isolation import dispatch, public_tools
from phybench.studio.catalog import get_task_config
from tools.evaluation.run_numerical_model import numeric_task


RESULT_FIELDS = ('valid', 'passed', 'status', 'failed_gates', 'outcome', 'errors')


def json_value(value):
    import numpy as np
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, Path):
        return str(value)
    raise TypeError(f'Unsupported baseline value: {type(value).__name__}')


@contextmanager
def stable_sources():
    """Cache source metadata in an isolated checkout, then detect any mutation."""
    from phybench.core import evaluator_freeze
    scan = evaluator_freeze._source_stamps
    stamps = scan()
    try:
        with patch.object(evaluator_freeze, '_source_stamps',
                          side_effect=lambda root=None: stamps if root is None else scan(root)):
            yield
    finally:
        if scan() != stamps:
            raise RuntimeError('Source changed during the behavior run; discard its output')


@contextmanager
def cache_pure_functions(specifications):
    """Optionally memoize explicitly selected, deterministic pure functions."""
    with ExitStack() as stack:
        for specification in specifications:
            module_name, separator, name = specification.partition(':')
            if not separator or not module_name or not name:
                raise ValueError('Pure function must be specified as module:function')
            module = importlib.import_module(module_name)
            original = getattr(module, name)
            stack.enter_context(patch.object(module, name, lru_cache(maxsize=100000)(original)))
        yield


@contextmanager
def cache_program_results(enabled):
    """Memoize deterministic response programs during isolated comparisons."""
    if not enabled:
        yield
        return
    from phybench.core.response_expression import Program
    original_init, original_run = Program.__init__, Program.run
    cache = OrderedDict()

    def init(program, model, variables):
        original_init(program, model, variables)
        program._comparison_key = json.dumps([model, sorted(variables)], sort_keys=True,
                                             separators=(',', ':'), allow_nan=False)

    def run(program, variables):
        key = (program._comparison_key,
               json.dumps(variables, sort_keys=True, separators=(',', ':'), allow_nan=False))
        if key in cache:
            cache.move_to_end(key)
            return copy.deepcopy(cache[key])
        value = original_run(program, variables)
        cache[key] = copy.deepcopy(value)
        if len(cache) > 20000:
            cache.popitem(last=False)
        return value

    with patch.object(Program, '__init__', init), patch.object(Program, 'run', run):
        yield


def answer_variants(answer, task_id):
    variants = {'reference': answer}
    missing = copy.deepcopy(answer)
    missing.pop('observation_review', None)
    missing.pop('measurement_assessment', None)
    variants['missing_review'] = missing
    malformed = copy.deepcopy(answer)
    malformed['measurement_assessment'] = {'anomaly_detected': 'invalid', 'affected_readings': []}
    variants['malformed_review'] = malformed
    wrong = copy.deepcopy(answer)
    assessment = wrong.get('measurement_assessment', {})
    if assessment.get('anomaly_detected'):
        wrong['measurement_assessment'] = {'anomaly_detected': False, 'affected_readings': []}
    else:
        wrong['measurement_assessment'] = {'anomaly_detected': True, 'affected_readings': [
            {'observation': {'reading_id': 'nonexistent-reading'}, 'quantity': 'unknown'}]}
    variants['wrong_review'] = wrong
    from phybench.core import discovery_result
    lookup = getattr(discovery_result, 'response_plugin', None)
    plugin = lookup(task_id) if lookup is not None else None
    legacy_limits = getattr(discovery_result, 'LIMITS', {})
    if ((plugin is not None or task_id in legacy_limits) and isinstance(answer.get('response_model'), dict)
            and isinstance(answer['response_model'].get('outputs'), dict)
            and answer['response_model']['outputs']):
        wrong_model = copy.deepcopy(answer)
        outputs = wrong_model['response_model']['outputs']
        output = next(iter(outputs))
        outputs[output] = '0'
        variants['wrong_model'] = wrong_model
        # These developer-only probes are derived privately from the active
        # evaluator and are never added to the public model contract.
        limits = plugin.response_limits if plugin is not None else legacy_limits[task_id]
        absolute, relative = limits[output]
        threshold = absolute if absolute > 0 else relative
        if threshold > 0:
            for label, direction in (('edge_inside', 0.0), ('edge_outside', math.inf)):
                candidate = copy.deepcopy(answer)
                expression = candidate['response_model']['outputs'][output]
                boundary = math.nextafter(float(threshold), direction)
                candidate['response_model']['outputs'][output] = (
                    f'({expression})+({boundary!r})' if absolute > 0
                    else f'({expression})*(1+({boundary!r}))')
                variants[label] = candidate
    return variants
def result_fields(result):
    return {field: result.get(field) for field in RESULT_FIELDS}


def boundary_variants(lab, plugin, answer, task_id):
    """Find adjacent representable passing/failing perturbations privately."""
    from phybench.core import discovery_result
    lookup = getattr(discovery_result, 'response_plugin', None)
    response = lookup(task_id) if lookup is not None else None
    limits = response.response_limits if response is not None else getattr(discovery_result, 'LIMITS', {}).get(task_id)
    model = answer.get('response_model')
    if not limits or not isinstance(model, dict) or not model.get('outputs'):
        return {}
    output = next(iter(model['outputs']))
    absolute, relative = limits[output]
    initial = absolute if absolute > 0 else relative
    if initial <= 0:
        return {}

    def candidate(amount):
        value = copy.deepcopy(answer)
        expression = value['response_model']['outputs'][output]
        value['response_model']['outputs'][output] = (
            f'({expression})+({amount!r})' if absolute > 0
            else f'({expression})*(1+({amount!r}))')
        return value

    def passed(amount):
        result = plugin.evaluate_episode(lab, candidate(amount))
        if not result['valid']:
            raise ValueError('Boundary probe did not produce a valid scientific submission')
        return result['passed']

    low, high = 0.0, float(initial)
    if not passed(low):
        raise ValueError('Boundary search requires a passing reference')
    for _ in range(32):
        if not passed(high):
            break
        low, high = high, high * 2
    else:
        raise ValueError('Boundary search could not bracket a failing answer')
    for _ in range(80):
        middle = (low + high) / 2
        if middle == low or middle == high:
            break
        if passed(middle):
            low = middle
        else:
            high = middle
    return {'boundary_inside': candidate(low), 'boundary_outside': candidate(high)}


def record(task_id, seed, level, track, *, search_boundaries=False):
    # Stable episode identifiers permit a later replay to use the exact same
    # recorded locators. This is confined to the developer baseline process.
    with patch('secrets.token_hex', return_value='0123456789abcdef'), \
         patch('uuid.uuid4', return_value=uuid.UUID('01234567-89ab-cdef-0123-456789abcdef')):
        return _record(task_id, seed, level, track, search_boundaries=search_boundaries)


def _record(task_id, seed, level, track, *, search_boundaries=False):
    plugin = get_robot_free_plugin(task_id)
    factory = plugin.create_lab if track == 'cli' else plugin.create_visual_lab
    with tempfile.TemporaryDirectory() as directory:
        lab = factory(seed=seed, difficulty=level, output_dir=directory)
        studio = get_task_config(task_id)
        numeric = numeric_task(task_id, lab) if track == 'cli' else None
        tools = public_tools(lab)
        public = {'help': dispatch(tools, {'name': 'help', 'args': [], 'kwargs': {}}),
                  'task_prompt': numeric.task_prompt if numeric else studio.task_prompt,
                  'tools': list(numeric.tools if numeric else studio.tools)}
        plugin.reference_solve(lab)
        answer = copy.deepcopy(lab.submitted_answer)
        transcript = copy.deepcopy(lab.transcript)
        variants = answer_variants(answer, task_id)
        if search_boundaries:
            variants.update(boundary_variants(lab, plugin, answer, task_id))
        results = {name: result_fields(plugin.evaluate_episode(lab, candidate))
                   for name, candidate in variants.items()}
        empty = factory(seed=seed, difficulty=level, output_dir=directory)
        empty_answer = copy.deepcopy(answer)
        empty_answer['measurement_assessment'] = {'anomaly_detected': False, 'affected_readings': []}
        results['zero_sampling'] = result_fields(plugin.evaluate_episode(empty, empty_answer))
        # Construct an over-budget evaluator state without invoking tools after
        # the reference's valid submission has closed the laboratory.
        lab._transcript.extend({'type': 'tool_call', 'name': 'help', 'arguments': {}}
                               for _ in range(201))
        results['over_budget'] = result_fields(plugin.evaluate_episode(lab, answer))
        return {'task': task_id, 'seed': seed, 'level': level, 'track': track,
                'public': public, 'answer': answer,
                'public_submission': copy.deepcopy(getattr(lab, '_reference_public_submission', None)),
                'variants': variants, 'transcript': transcript, 'results': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument('--tasks', nargs='+')
    selection.add_argument('--formal', action='store_true', help='Use the current formal task selection')
    parser.add_argument('--exclude', nargs='*', default=[])
    parser.add_argument('--seeds', type=int, nargs='+', default=list(range(20)))
    parser.add_argument('--track', choices=('cli', 'visual'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--cache-pure', action='append', default=[], metavar='MODULE:FUNCTION')
    parser.add_argument('--cache-program', action='store_true')
    parser.add_argument('--search-boundaries', action='store_true')
    args = parser.parse_args()
    if args.formal:
        from tools.evaluation.formal_tasks import formal_task_ids
        args.tasks = [task for task in formal_task_ids() if task not in args.exclude]
    elif args.exclude:
        parser.error('--exclude requires --formal')
    if not args.tasks:
        parser.error('the selected task set is empty')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with stable_sources(), cache_pure_functions(args.cache_pure), cache_program_results(args.cache_program):
        return record_all(args)


def record_all(args):
    failures = 0
    with args.output.open('x', encoding='utf-8') as stream:
        for task in args.tasks:
            for seed in args.seeds:
                for level in ('L1', 'L2', 'L3', 'L4'):
                    try:
                        row = record(task, seed, level, args.track, search_boundaries=args.search_boundaries)
                    except Exception:
                        failures += 1
                        row = {'task': task, 'seed': seed, 'level': level,
                               'track': args.track, 'error': traceback.format_exc()}
                    try:
                        encoded = json.dumps(row, ensure_ascii=False, default=json_value, allow_nan=False)
                    except (TypeError, ValueError):
                        failures += 1
                        row = {'task': task, 'seed': seed, 'level': level, 'track': args.track,
                               'error': 'Behavior record is not strict JSON'}
                        encoded = json.dumps(row, ensure_ascii=False, allow_nan=False)
                    stream.write(encoded + '\n')
                    stream.flush()
                    print(task, seed, level, 'ERROR' if 'error' in row else 'recorded', flush=True)
    return int(failures != 0)


if __name__ == '__main__':
    raise SystemExit(main())
