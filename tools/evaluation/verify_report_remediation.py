"""Offline feasibility audit; trusted visual references are NOT pixel readers."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile

from phybench.core.scoring import tool_calls
from phybench.robot_free.plugins import get_robot_free_plugin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, nargs='+', default=[0, 7, 1000])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = json.loads(args.report.read_text(encoding='utf-8'))
    rows = []
    for task in sorted({row['task'] for row in source['rows']}):
        plugin = get_robot_free_plugin(task)
        for track, factory in [('numeric', plugin.create_lab), ('visual_reference', plugin.create_visual_lab)]:
            for level in ('L1', 'L2', 'L3'):
                for seed in args.seeds:
                    row = dict(task=task, track=track, difficulty=level, seed=seed)
                    try:
                        with tempfile.TemporaryDirectory() as directory:
                            lab = factory(seed=seed, output_dir=Path(directory), difficulty=level)
                            plugin.reference_solve(lab)
                            result = plugin.evaluate_episode(lab, lab.submitted_answer)
                            count = len(tool_calls(lab))
                            row.update(passed=result['passed'] and count <= 200,
                                       failed_gates=result['failed_gates'], calls=count,
                                       version=result['version'], evaluator_sha256=result['evaluator_sha256'])
                    except Exception as exc:
                        row.update(passed=False, error=f'{type(exc).__name__}: {exc}')
                    rows.append(row)
                    with (args.output / 'rows.jsonl').open('a', encoding='utf-8') as stream:
                        stream.write(json.dumps(row) + '\n')
        print(task, sum(r['passed'] for r in rows if r['task'] == task), 'passed', flush=True)
    summary = dict(total=len(rows), passed=sum(r['passed'] for r in rows),
                   source_report_sha256=hashlib.sha256(args.report.read_bytes()).hexdigest(),
                   interpretation='Trusted reference feasibility and tool budgets only; no model calls or RTX rendering.',
                   failures=[r for r in rows if not r['passed']])
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary), flush=True)
    return int(bool(summary['failures']))


if __name__ == '__main__':
    raise SystemExit(main())
