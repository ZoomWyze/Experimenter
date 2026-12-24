"""CPU reference matrix. Visual factories use privileged display oracles, not RTX."""
import argparse
import importlib
import json
from pathlib import Path

TASKS = ('buffer_prep', 'spectral_mixture_prep', 'refraction', 'ph_meter_fault', 'rc_circuit_fault')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, default=20)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    rows = []
    for task in TASKS:
        api = importlib.import_module(f'phybench.tasks.{task}.robot_free')
        for level in ('L1', 'L2', 'L3'):
            for track in ('numeric', 'privileged_visual'):
                factory = api.create_lab if track == 'numeric' else api.create_visual_lab
                for seed in range(args.seeds):
                    lab = factory(seed=seed, difficulty=level, output_dir=args.output/task/level/track/str(seed))
                    api.reference_solve(lab)
                    result = api.evaluate_episode(lab, lab.submitted_answer)
                    rows.append(dict(task=task, level=level, track=track, seed=seed,
                                     passed=result['passed'], outcome=result['outcome'],
                                     task_version=result['version'], evaluator_sha256=result['evaluator_sha256']))
        subset = [r for r in rows if r['task'] == task]
        print(task, sum(r['passed'] for r in subset), '/', len(subset), flush=True)
    report = dict(kind='CPU display-oracle development validation; not RTX or real model evaluation',
                  passed=sum(r['passed'] for r in rows), total=len(rows), rows=rows)
    (args.output/'summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if report['passed'] != report['total']: raise SystemExit(1)


if __name__ == '__main__': main()
