"""Persist final L4 episodes using the immutable review source, never overwrite pilots."""
import contextlib,json,os,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BATCH=ROOT/'runs/experiment-audit-20261124-diagnosis-third-two'
def main():
    snapshot=ROOT/'.runtime/diagnosis-third-review-v6'
    sys.path[:0]=[str(snapshot/'src'),str(snapshot)]
    os.chdir(snapshot)
    from phybench.robot_free.runner import run_episode
    assert Path(sys.modules['phybench'].__file__).resolve().is_relative_to(snapshot.resolve())
    out=BATCH/'final-entrypoint-runs';out.mkdir(exist_ok=True)
    rows=[]
    for task in ('ph_meter_fault','rc_circuit_fault'):
        path=out/(task+'-L4');start=time.time()
        with (out/(task+'.log')).open('w',encoding='utf8') as f,contextlib.redirect_stdout(f):
            r=run_episode(task_id=task,seed=31,difficulty='L4',output_dir=path)
        rows.append(dict(task=task,seed=31,level='L4',passed=r['passed'],valid=r['valid'],path=str(path),
                         evaluator_sha256=r['evaluator_sha256'],elapsed_seconds=time.time()-start))
    (out/'invocation.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(snapshot),interpreter=sys.executable,source_snapshot=str(snapshot),rows=rows),indent=2),encoding='utf8')
    assert all(r['passed'] and r['valid'] for r in rows)
    print([(r['task'],r['passed']) for r in rows])
if __name__=='__main__':main()
