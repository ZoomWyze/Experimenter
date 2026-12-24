"""CPU review of all registered preparation tasks; no model or GPU calls.

Reference and display-oracle success establishes feasibility, not agent skill.
Blind replay establishes the transferability of one fixed recipe, not a bound
on every possible strategy. Never overwrite an earlier phase's evidence.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import importlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT), str(Path(__file__).parent)]
from phybench.tasks import BUILTIN_TASKS
from tools.evaluation.audit_diagnosis_comprehensive import inventory, digest, assets


def write(path, value):
    def scalar(item):
        if hasattr(item, 'item'):
            return item.item()
        if isinstance(item, Path):
            return str(item)
        raise TypeError(type(item).__name__)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=scalar) + '\n', encoding='utf8')


def api(task):
    return importlib.import_module('phybench.tasks.' + task + '.robot_free')


def anomaly_count(lab):
    model = lab._model
    if hasattr(model, 'disturbance_events'):
        return len(model.disturbance_events)
    if hasattr(lab, '_fault'):
        return sum(bool(value[1]) for value in lab._fault.cache.values())
    if hasattr(model, '_display_cache'):
        return sum(bool(value[1]) for value in model._display_cache.values())
    if hasattr(lab, '_anomaly_used'):
        return int(lab._anomaly_used)
    if hasattr(lab, 'anomaly_used'):
        return int(lab.anomaly_used)
    return int(any(getattr(model, name, None) is not None
                   for name in ('anomaly_id', 'tlc_anomaly_id')))


def reference(tasks, out, seeds):
    rows = []
    for task in tasks:
        module = api(task.id)
        for level in task.metadata['difficulties']:
            for track, factory in (('cli', module.create_lab), ('visual-display-oracle', module.create_visual_lab)):
                for seed in seeds:
                    row = dict(task=task.id, version=task.metadata['version'], level=level, track=track, seed=seed)
                    try:
                        with tempfile.TemporaryDirectory() as tmp:
                            lab = factory(seed=seed, difficulty=level, output_dir=tmp)
                            module.reference_solve(lab)
                            result = module.evaluate_episode(lab, lab.submitted_answer)
                            row.update(passed=result['passed'], outcome=result['outcome'], calls=result['diagnostics']['tool_requests'],
                                       details=result.get('details'), anomaly_events=anomaly_count(lab),
                                       failed=result['failed_gates'], infra_error=None)
                            if seed == seeds[0]:
                                sample = out / 'episodes' / task.id / level / track
                                write(sample / 'result.json', result)
                                write(sample / 'transcript.json', lab.transcript)
                    except Exception:
                        row.update(passed=False, exception=traceback.format_exc())
                    rows.append(row)
            write(out / 'reference-matrix.json', rows)
            selected = [r for r in rows if r['task'] == task.id and r['level'] == level]
            print(task.id, level, sum(r['passed'] for r in selected), '/', len(selected), flush=True)
    return all(r['passed'] for r in rows)


def science(tasks, out, seeds):
    from tools.evaluation import check_preparation_result_only as first
    from tools.evaluation import preparation_l4_science as first_real
    from tools.evaluation import check_extraction_distillation_result_only as second
    from tools.evaluation import check_column_enzyme_result_only as third
    from tools.evaluation import audit_preparation_fourth_pair as fourth
    from tools.evaluation import audit_preparation_fifth_pair as fifth
    rows = []
    for task in tasks:
        for level in ('L3', 'L4'):
            for seed in seeds:
                row = dict(task=task.id, level=level, seed=seed)
                try:
                    with tempfile.TemporaryDirectory() as tmp:
                        if task.id == 'protein_working_solution_prep':
                            value = first.protein_science(seed) if level == 'L3' else first_real.protein_science(seed, Path(tmp), first.minimax)
                        elif task.id == 'spectral_mixture_prep':
                            from tools.evaluation.spectral_nonlinearity import science as spectral_science
                            value = spectral_science(seed,level,Path(tmp))
                        elif task.id == 'acid_base_liquid_liquid_extraction':
                            value = second.extraction_science(seed, level, Path(tmp))
                        elif task.id == 'batch_distillation_prep':
                            value = second.distillation_science(seed, level, Path(tmp))
                        elif task.id == 'column_chromatography_prep':
                            value = third.column_science(seed, level, tmp)
                        elif task.id == 'enzyme_fractionation_prep':
                            value = third.enzyme_science(seed, level, tmp)
                        elif task.id == 'isopentyl_acetate_prep':
                            value = fourth.ester_science(api(task.id), seed, level, tmp)
                        elif task.id == 'recrystallization_prep':
                            value = fourth.crystal_science(api(task.id), seed, level, tmp)
                        elif task.id == 'buffer_prep':
                            value = fifth.buffer_science(api(task.id), seed, level, tmp)
                        else:
                            raise ValueError(f'No science audit registered for {task.id}')
                    row.update(value)
                    if 'version' in value:
                        row['legacy_design_version'] = value['version']
                    row['version'] = task.metadata['version']
                    row.setdefault('passed', bool(value.get('baseline_rejected') and value.get('corrected_passed')))
                except Exception:
                    row.update(passed=False, exception=traceback.format_exc())
                rows.append(row)
            write(out / 'science-matrix.json', rows)
            print(task.id, level, 'science', sum(r['passed'] for r in rows if r['task'] == task.id and r['level'] == level), '/', len(seeds), flush=True)
    return all(r['passed'] for r in rows)


def tests(tasks, out, seeds):
    names = ['tests.unit.' + p.stem for p in sorted((ROOT / 'tests/unit').glob('test_preparation*.py'))]
    names += ['tests.unit.test_' + t.id for t in tasks if (ROOT / 'tests/unit' / ('test_' + t.id + '.py')).exists()]
    names += ['tests.unit.test_task_conformance', 'tests.unit.test_level_blind',
              'tests.unit.test_numerical_isolation', 'tests.unit.test_task_registry']
    loaded = unittest.defaultTestLoader.loadTestsFromNames(names)
    selected = {}
    def flatten(suite):
        for item in suite:
            if isinstance(item, unittest.TestSuite):
                yield from flatten(item)
            else:
                yield item
    excluded = []
    for test in flatten(loaded):
        if test.id().endswith('TaskConformanceTests.test_reference_passes_every_level_on_both_tracks'):
            excluded.append(test.id())
        else:
            selected[test.id()] = test
    write(out / 'test-selection.json', dict(modules=names, ids=list(selected), excluded_redundant_reference=excluded))
    coverage = []
    def wrap(task, factory, original):
        def create(*args, **kwargs):
            lab = original(*args, **kwargs)
            coverage.append(dict(task=task, factory=factory, level=lab.difficulty, seed=lab.seed))
            return lab
        return create
    with contextlib.ExitStack() as stack:
        # This shared broker test normally traverses the entire registry. Keep
        # its real dispatch path but explicitly scope its task loop to this audit.
        isolation_tests = importlib.import_module('tests.unit.test_numerical_isolation')
        stack.enter_context(patch.object(isolation_tests, 'ROBOT_FREE_PLUGINS', tuple(t.id for t in tasks)))
        for task in tasks:
            module = api(task.id)
            for factory in ('create_lab', 'create_visual_lab'):
                stack.enter_context(patch.object(module, factory, wrap(task.id, factory, getattr(module, factory))))
        with (out / 'unittest.log').open('w', encoding='utf8') as log:
            result = unittest.TextTestRunner(stream=log, verbosity=2).run(unittest.TestSuite(selected.values()))
    write(out / 'test-coverage.json', coverage)
    write(out / 'test-results.json', dict(executions=result.testsRun, unique_ids=len(selected),
          failures=[dict(id=t.id(), traceback=e) for t, e in result.failures],
          errors=[dict(id=t.id(), traceback=e) for t, e in result.errors],
          skipped=[dict(id=t.id(), reason=e) for t, e in result.skipped]))
    print('tests', result.testsRun, 'failures', len(result.failures), 'errors', len(result.errors), flush=True)
    return result.wasSuccessful()


def baselines(tasks, out, seeds):
    """Replay one L1 and one L3 developer recipe, ignoring every new observation.

    Specimen-generating measurements remain in the tape to preserve IDs/material
    losses; no observation changes subsequent controls. This is blind open-loop
    operation, not a claim that no measurement operation was invoked.
    """
    rows = []
    for task in tasks:
        module = api(task.id)
        for origin in ('L1', 'L3'):
            with tempfile.TemporaryDirectory() as tmp:
                source = module.create_lab(seed=17, difficulty=origin, output_dir=tmp)
                module.reference_solve(source)
                tape = [copy.deepcopy(r) for r in source.transcript if r['type'] == 'tool_call'
                        and r['name'] not in ('help', 'state_hypothesis', 'record_prediction', 'commit_plan', 'observe', 'read_instruments')]
                for entry in tape:
                    if entry['name'] == 'submit':
                        entry['arguments'] = {k: v for k, v in entry['arguments'].items()
                                              if k in ('beaker_id', 'batch_id', 'batch_revision')}
                write(out / 'tapes' / (task.id + '-' + origin + '.json'), tape)
                for level in task.metadata['difficulties']:
                    for seed in seeds:
                        lab = module.create_lab(seed=seed, difficulty=level, output_dir=tmp)
                        errors = []
                        try:
                            for entry in tape:
                                result = getattr(lab, entry['name'])(**entry['arguments'])
                                if not result['success']:
                                    errors.append(dict(name=entry['name'], message=result['message']))
                            result = module.evaluate_episode(lab, lab.submitted_answer)
                            row = dict(task=task.id, origin_level=origin, origin_seed=17, level=level, seed=seed,
                                       passed=result['passed'], calls=result['diagnostics']['tool_requests'], failed=result['failed_gates'],
                                       tool_errors=errors, outcome=result['outcome'])
                        except Exception:
                            row = dict(task=task.id, origin_level=origin, origin_seed=17, level=level, seed=seed,
                                       passed=False, exception=traceback.format_exc(), tool_errors=errors)
                        rows.append(row)
                    chosen = rows[-len(seeds):]
                    print(task.id, origin, '->', level, 'blind replay', sum(r['passed'] for r in chosen), '/', len(chosen), flush=True)
            write(out / 'blind-replay-matrix.json', rows)
    return not any('exception' in r for r in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('inventory', 'reference', 'science', 'tests', 'assets', 'baselines'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', nargs='+', type=int, default=list(range(8)) + [71, 137, 503, 917])
    parser.add_argument('--tasks', nargs='+')
    args = parser.parse_args()
    tasks = [t for t in BUILTIN_TASKS.values() if t.metadata.get('task_type') == 'preparation']
    if args.tasks:
        assert set(args.tasks) <= {t.id for t in tasks}
        tasks = [t for t in tasks if t.id in args.tasks]
    assert args.seeds and all(0 <= seed < 1000 for seed in args.seeds)
    os.environ['PHYBENCH_CONFORMANCE_TASKS'] = ','.join(t.id for t in tasks)
    os.environ['PHYBENCH_ENABLED_TASKS'] = ','.join(t.id for t in tasks)
    os.environ.setdefault('PHYBENCH_STUDIO_ACCESS_TOKEN', 'local-audit-' + 'x' * 32)
    args.output.mkdir(parents=True, exist_ok=True)
    command_path = args.output / (args.phase + '-command.json')
    if command_path.exists():
        raise FileExistsError('Use a new directory; do not overwrite earlier invocation evidence')
    command = dict(argv=sys.orig_argv, cwd=str(Path.cwd()), interpreter=sys.executable,
                   tasks=[t.id for t in tasks], seeds=args.seeds, started_unix=time.time(),
                   tool_sha256=digest(Path(__file__)), no_model_calls=True, no_rtx=True)
    write(command_path, command)
    ok = False
    try:
        if args.phase == 'inventory':
            inventory(tasks, args.output)
            ok = True
        else:
            ok = globals()[args.phase](tasks, args.output, args.seeds)
    finally:
        command.update(elapsed_seconds=time.time() - command['started_unix'], exit_code=int(not ok))
        write(command_path, command)
    return command['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
