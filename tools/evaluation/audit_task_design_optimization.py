"""Development-only reference matrix; CPU visual bypass is not an RTX/model run."""
import argparse
import importlib
import json
import tempfile
from pathlib import Path

from phybench.core.scoring import tool_calls

TASKS = (
    'acid_base_liquid_liquid_extraction',
    'opamp_distortion_diagnosis',
    'thermal_conductivity_identification', 'venturi_meter_fault_diagnosis',
    'protein_working_solution_prep', 'column_chromatography_prep',
    'double_slit_geometry_identification',
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, default=20)
    parser.add_argument('--tasks', nargs='+', choices=TASKS, default=TASKS)
    args = parser.parse_args()
    if not 1 <= args.seeds <= 1000:
        parser.error('Use development seeds 0..999 only')
    results = []
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        for task in args.tasks:
            api = importlib.import_module('phybench.tasks.' + task + '.robot_free')
            for level in ('L1', 'L2', 'L3'):
                for track, factory in (('numeric-reference', api.create_lab),
                                       ('visual-display-bypass-reference', api.create_visual_lab)):
                    for seed in range(args.seeds):
                        lab = factory(seed=seed, difficulty=level, output_dir=directory)
                        row = dict(task=task, level=level, track=track, seed=seed)
                        try:
                            api.reference_solve(lab)
                            result = api.evaluate_episode(lab, lab.submitted_answer)
                            row.update(passed=result['passed'], version=result['version'],
                                       failed_gates=result['failed_gates'], score=result['score'],
                                       calls=len(tool_calls(lab)),
                                       readings=len(lab.submitted_answer['measurements']),
                                       task_sha256=result['task_sha256'])
                        except Exception as exc:
                            row.update(passed=False, error=repr(exc), calls=len(tool_calls(lab)))
                        row['within_budget'] = row['calls'] <= 200
                        results.append(row)
            subset = [r for r in results if r['task'] == task]
            print(task, sum(r['passed'] and r['within_budget'] for r in subset), '/', len(subset),
                  'max calls', max(r['calls'] for r in subset), flush=True)
            args.output.write_text(json.dumps(dict(
                kind='development-reference-matrix', real_model=False, rtx=False,
                visual_uses_privileged_display_interface=True, seeds=list(range(args.seeds)),
                results=results), indent=2), encoding='utf-8')
    return int(any(not r['passed'] or not r['within_budget'] for r in results))


if __name__ == '__main__':
    raise SystemExit(main())
