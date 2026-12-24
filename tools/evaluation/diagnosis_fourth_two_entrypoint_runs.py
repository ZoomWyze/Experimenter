"""Persist actual trusted-runner L4 artifacts for review, without model requests."""
import contextlib,json,os,sys,time
from pathlib import Path
from phybench.robot_free.runner import run_episode
out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT'])
rows=[]
for task in ('calorimeter_fault_diagnosis','opamp_distortion_diagnosis'):
    path=out/'entrypoint-runs'/(task+'-L4')
    path.parent.mkdir(exist_ok=True)
    start=time.time()
    with (path.parent/(task+'.log')).open('w',encoding='utf8') as stream,contextlib.redirect_stdout(stream):
        r=run_episode(task_id=task,seed=31,difficulty='L4',output_dir=path)
    rows.append(dict(task=task,seed=31,level='L4',mode='trusted reference, actual runner and dashboard',
                     passed=r['passed'],valid=r['valid'],elapsed_seconds=time.time()-start,
                     evaluator_sha256=r['evaluator_sha256'],path=str(path)))
(out/'entrypoint-runs/invocation.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,rows=rows),indent=2),encoding='utf8')
assert all(r['passed'] and r['valid'] for r in rows)
print([(r['task'],r['passed']) for r in rows])
