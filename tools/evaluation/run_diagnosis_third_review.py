"""Record each local review command before and after its actual execution."""
import argparse,json,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BATCH=ROOT/'runs/experiment-audit-20261124-diagnosis-third-two'
def main():
    p=argparse.ArgumentParser();p.add_argument('snapshot');p.add_argument('job',choices=['tests','migrated-tests','matrix','independent','science','guessing','assets','entrypoints','contracts'])
    a=p.parse_args();snapshot=ROOT/'.runtime'/a.snapshot
    jobs={
      'tests':['tools/evaluation/run_diagnosis_third_two_tests.py','--name','tests'],
      'matrix':['tools/evaluation/audit_diagnosis_third_two.py'],
      'independent':['tools/evaluation/audit_diagnosis_third_two.py','--seeds','71','137','503','917','--name','independent-matrix'],
      'science':['tools/evaluation/diagnosis_third_two_science.py'],
      'guessing':['tools/evaluation/diagnosis_third_two_guessing.py'],
      'assets':['tools/evaluation/diagnosis_third_two_assets.py'],
      'entrypoints':['tools/evaluation/diagnosis_third_two_entrypoint_runs.py'],
      'contracts':['tools/evaluation/freeze_result_only_contracts.py','--tasks','ph_meter_fault','rc_circuit_fault','--check'],
      'migrated-tests':['tools/evaluation/run_diagnosis_third_two_tests.py','--name','migrated-tests','--modules']+json.loads((BATCH/'migrated-test-selectors.json').read_text(encoding='utf8'))}
    cmd=[sys.executable,str(snapshot/'verify.py')]+jobs[a.job]
    record=dict(command=cmd,cwd=str(ROOT),interpreter=sys.executable,snapshot=str(snapshot),started_unix=time.time())
    path=BATCH/(a.job+'-command.json');path.write_text(json.dumps(record,indent=2),encoding='utf8')
    with (BATCH/(a.job+'-command.log')).open('w',encoding='utf8') as f:
        done=subprocess.run(cmd,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT)
    record.update(exit_code=done.returncode,elapsed_seconds=time.time()-record['started_unix'])
    path.write_text(json.dumps(record,indent=2),encoding='utf8')
    print(a.job,done.returncode,flush=True)
    if done.returncode:print((BATCH/(a.job+'-command.log')).read_text(encoding='utf8')[-8000:])
    return done.returncode
if __name__=='__main__':raise SystemExit(main())
