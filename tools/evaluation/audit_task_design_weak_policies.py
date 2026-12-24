"""Explicit development ablations, never real-model scores."""
import argparse
import ast
import importlib
import inspect
import json
import tempfile
from pathlib import Path


def function_from_source(source, namespace):
    tree = ast.parse(source)
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name == 'reference_solve')
    scope = dict(namespace)
    exec(compile(ast.Module(body=[function], type_ignores=[]), '<development-ablation>', 'exec'), scope)
    return scope['reference_solve']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    results = []
    cases = (
        ('opamp_distortion_diagnosis', 'L2', 'old-first-acquisition-repeat-only', 30),
        ('column_chromatography_prep', 'L3', 'all-evidence-but-fixed-eluent-0.5', 100),
    )
    with tempfile.TemporaryDirectory() as directory:
        for task, level, strategy, seeds in cases:
            api = importlib.import_module('phybench.tasks.' + task + '.robot_free')
            if task.startswith('column'):
                source = inspect.getsource(api.reference_solve).replace('strength=max(scouting)[1]', 'strength=.5')
            else:
                source = (args.baseline / 'src/phybench/tasks' / task / 'robot_free.py').read_text(encoding='utf-8')
            policy = function_from_source(source, vars(api))
            for seed in range(seeds):
                lab = api.create_lab(seed=seed, difficulty=level, output_dir=directory)
                row = dict(task=task, level=level, strategy=strategy, seed=seed)
                try:
                    policy(lab)
                    result = api.evaluate_episode(lab, lab.submitted_answer)
                    row.update(passed=result['passed'], failed_gates=result['failed_gates'],
                               version=result['version'], task_sha256=result['task_sha256'])
                except Exception as exc:
                    row.update(passed=False, error=repr(exc))
                results.append(row)
            subset = [r for r in results if r['task'] == task]
            print(task, strategy, sum(r['passed'] for r in subset), '/', seeds, flush=True)
            args.output.write_text(json.dumps(dict(kind='development-policy-ablation', real_model=False,
                                                   results=results), indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
