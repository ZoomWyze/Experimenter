"""Zero-observation textbook and random-map developer baselines (CPU only)."""
import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]
from phybench.tasks.restriction_map_identification import robot_free as api


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, default=100)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (ROOT/'src/phybench/tasks/restriction_map_identification').rglob('*.py')}
    (args.output/'command.json').write_text(json.dumps(dict(argv=sys.argv,
        cwd=str(Path.cwd()), interpreter=sys.executable, source_manifest=manifest), indent=2)+'\n')
    rows = []
    for seed in range(args.seeds):
        # Independent of the specimen stream, with no data or truth access.
        rng = np.random.default_rng(np.random.SeedSequence([seed, 280811]))
        length = int(rng.integers(90, 151))*96
        n = int(rng.integers(3, 5))
        sites = rng.choice(96, 2*n, replace=False).tolist()
        answers = dict(textbook=dict(total_length_bp=9600.,
            sites_a_bp=[0., 2000., 5600.], sites_b_bp=[1200., 3800., 8000.]),
            random=dict(total_length_bp=length,
                sites_a_bp=[x*length/96 for x in sites[:n]],
                sites_b_bp=[x*length/96 for x in sites[n:]]))
        for level in ('L1', 'L2', 'L3', 'L4'):
            for mode, answer in answers.items():
                with tempfile.TemporaryDirectory() as tmp:
                    lab = api.create_lab(seed=seed, difficulty=level, output_dir=tmp)
                    assert not lab.events
                    assert lab.submit(**answer)['success']
                    result = api.evaluate_episode(lab, answer)
                    assert result['valid']
                    rows.append(dict(seed=seed, difficulty=level, mode=mode,
                        acquisitions=0, requests=lab._calls,
                        scientific_result_correct=result['outcome']['scientific_result_correct'],
                        complete_task_success=result['passed'], valid=True))
    (args.output/'matrix.json').write_text(json.dumps(rows, indent=2)+'\n')
    summary = dict(exit_code=0, rows=len(rows), valid=len(rows),
        scientific_correct=sum(r['scientific_result_correct'] for r in rows),
        complete_success=sum(r['complete_task_success'] for r in rows))
    (args.output/'exit.json').write_text(json.dumps(summary, indent=2)+'\n')
    print(json.dumps(summary))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
