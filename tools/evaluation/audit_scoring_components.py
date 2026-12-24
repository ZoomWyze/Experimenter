"""Reproducible development-seed audit; never rewrites historical scores.

Visual references use privileged display hooks, not rendered/model recognition.
Run with PYTHONPATH=src and Python >=3.10.
"""
import argparse
import copy
import json
import tempfile
import traceback
from pathlib import Path

from phybench.studio.catalog import TASKS
from phybench.robot_free.plugins import get_robot_free_plugin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--seeds', type=int, nargs='+', default=[0])
    parser.add_argument('--tasks', nargs='+', choices=sorted(TASKS))
    args = parser.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for task in sorted(args.tasks or TASKS):
        plugin = get_robot_free_plugin(task)
        for level in ('L1', 'L2', 'L3'):
            for track in ('numeric', 'visual'):
                for seed in args.seeds:
                    row = dict(task=task, level=level, track=track, seed=seed)
                    try:
                        with tempfile.TemporaryDirectory() as directory:
                            factory = plugin.create_lab if track == 'numeric' else plugin.create_visual_lab
                            lab = factory(seed=seed, difficulty=level, output_dir=Path(directory))
                            plugin.reference_solve(lab)
                            answer = copy.deepcopy(lab.submitted_answer)
                            result = plugin.evaluate_episode(lab, answer)
                            row.update({k: result.get(k) for k in ('passed', 'score', 'version', 'score_components', 'score_weights', 'hard_gates', 'failed_gates', 'evaluator_sha256')})
                            probes = {}
                            for name, measurements in [('empty', []), ('single', answer.get('measurements', [])[:1]), ('duplicate', answer.get('measurements', [])[:1]*20)]:
                                changed = copy.deepcopy(answer)
                                changed['measurements'] = measurements
                                tested = plugin.evaluate_episode(lab, changed)
                                probes[name] = {k: tested.get(k) for k in ('passed', 'score', 'failed_gates')}
                            row['evidence_probes'] = probes
                    except Exception:
                        row['error'] = traceback.format_exc()
                    rows.append(row)
                    (output/'audit.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
        print(task, 'done', flush=True)


if __name__ == '__main__':
    main()
