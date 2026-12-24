"""Local developer audit: no model requests, remote actions or RTX claims."""
from __future__ import annotations
import argparse
import importlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

TASKS = ('gas_seal_diagnosis', 'venturi_meter_fault_diagnosis')
ROOT = Path(__file__).resolve().parents[2]
BATCH = Path(os.environ.get('DIAGNOSIS_AUDIT_OUTPUT', ROOT/'runs/experiment-audit-20261124-diagnosis-next-two'))

def run_matrix(seeds, *, name='reference-matrix'):
    from phybench.tasks import get_task
    rows = []
    for task in TASKS:
        api = importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in get_task(task).metadata['difficulties']:
            for track, factory in [('cli', api.create_lab), ('visual-display-oracle', api.create_visual_lab)]:
                for seed in seeds:
                    with tempfile.TemporaryDirectory() as directory:
                        lab = factory(seed=seed, output_dir=Path(directory), difficulty=level)
                        api.reference_solve(lab)
                        result = api.evaluate_episode(lab, lab.submitted_answer)
                        rows.append(dict(task=task, version=result['version'], level=level, track=track,
                                         seed=seed, fault=lab.truth().get('initial_seal_status', lab.truth().get('fault')),
                                         power=getattr(lab._model, 'power', None),
                                         success=result['passed'], scientific=result['outcome']['scientific_result_correct'],
                                         valid=result['valid'], budget=result['outcome']['budget_compliant'],
                                         calls=result['diagnostics']['tool_requests'], errors=result['outcome']['errors'],
                                         anomalies=list(lab._model.anomalies), infra_error=None))
                        if not result['passed']:
                            print('FAIL', task, level, track, seed, result['reason'], result['outcome']['errors'], flush=True)
            print(task, level, 'completed', flush=True)
            (BATCH/(name+'.json')).write_text(json.dumps(rows, indent=2)+'\n', encoding='utf8')
    BATCH.mkdir(parents=True, exist_ok=True)
    (BATCH/(name+'.json')).write_text(json.dumps(rows, indent=2)+'\n', encoding='utf8')
    summary = dict(executions=len(rows), successes=sum(r['success'] for r in rows),
                   max_calls=max(r['calls'] for r in rows), seeds=list(seeds),
                   visual_mode='privileged display oracle; no pixels or RTX')
    print(json.dumps(summary), flush=True)
    return all(r['success'] for r in rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seeds', type=int, nargs='+', default=list(range(20)))
    parser.add_argument('--name', default='reference-matrix')
    args=parser.parse_args()
    BATCH.mkdir(parents=True,exist_ok=True)
    start=time.time()
    log=dict(argv=sys.argv, cwd=str(Path.cwd()), interpreter=sys.executable, seeds=args.seeds,
             tasks=list(TASKS), mode='cli and privileged visual display oracle', started_unix=start)
    (BATCH/(args.name+'-invocation.json')).write_text(json.dumps(log,indent=2),encoding='utf8')
    success=run_matrix(args.seeds,name=args.name)
    log.update(elapsed_seconds=time.time()-start,exit_code=0 if success else 1)
    (BATCH/(args.name+'-invocation.json')).write_text(json.dumps(log,indent=2),encoding='utf8')
    return log['exit_code']

if __name__=='__main__':
    raise SystemExit(main())
