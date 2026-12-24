"""Record exact local review commands and outcomes, preserving source freezing."""
import argparse,json,os,shutil,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BATCH=ROOT/'runs/experiment-audit-20261124-diagnosis-fifth-two'
def main():
    p=argparse.ArgumentParser();p.add_argument('snapshot');p.add_argument('job',choices=['tests','matrix','independent','science','guessing','assets','entrypoints','contracts','validation'])
    a=p.parse_args();snapshot=ROOT/'.runtime'/a.snapshot
    jobs={
      'validation':['tools/evaluation/diagnosis_fifth_two_validation.py'],
      'tests':['tools/evaluation/run_diagnosis_fifth_two_tests.py'],
      'matrix':['tools/evaluation/audit_diagnosis_fifth_two.py'],
      'independent':['tools/evaluation/audit_diagnosis_fifth_two.py','--seeds','71','137','503','917','--name','independent-matrix'],
      'science':['tools/evaluation/diagnosis_fifth_two_science.py'],
      'guessing':['tools/evaluation/diagnosis_fifth_two_guessing.py'],
      'assets':['tools/evaluation/diagnosis_fifth_two_assets.py'],
      'entrypoints':['tools/evaluation/diagnosis_fifth_two_entrypoint_runs.py'],
      'contracts':['tools/evaluation/freeze_result_only_contracts.py','--tasks','coupled_assay_diagnosis','reactor_mixing_diagnosis','--check']}
    command=[sys.executable,str(snapshot/'verify.py')]+jobs[a.job]
    path=BATCH/(a.job+'-command.json')
    if path.exists():
        previous=json.loads(path.read_text(encoding='utf8'))
        if previous.get('exit_code')==0:raise RuntimeError('completed review job already exists; preserve it and use a separately named invocation')
        archive=BATCH/'pilots'/(a.job+'-retry-'+str(time.time_ns()));archive.mkdir(parents=True)
        for f in (path,BATCH/(a.job+'-command.log')):
            if f.exists():shutil.copy2(f,archive/f.name)
        for name in {'matrix':['reference-matrix-invocation.json','reference-matrix.json'],
                     'independent':['independent-matrix-invocation.json','independent-matrix.json']}.get(a.job,[]):
            if (BATCH/name).exists():shutil.copy2(BATCH/name,archive/name)
    threads=dict(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_MAX_THREADS='1')
    record=dict(command=command,cwd=str(ROOT),interpreter=sys.executable,snapshot=str(snapshot),started_unix=time.time(),python_utf8=True,thread_limits=threads)
    path=BATCH/(a.job+'-command.json');path.write_text(json.dumps(record,indent=2),encoding='utf8')
    with (BATCH/(a.job+'-command.log')).open('w',encoding='utf8') as f:
        done=subprocess.run(command,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1',**threads})
    record.update(exit_code=done.returncode,elapsed_seconds=time.time()-record['started_unix']);path.write_text(json.dumps(record,indent=2),encoding='utf8')
    print(a.job,done.returncode,flush=True)
    if done.returncode:print((BATCH/(a.job+'-command.log')).read_text(encoding='utf8',errors='replace')[-8000:])
    return done.returncode
if __name__=='__main__':raise SystemExit(main())
