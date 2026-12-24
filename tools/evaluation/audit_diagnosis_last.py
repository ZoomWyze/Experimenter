"""Display-only local reference matrix with exact invocation and source identity."""
import argparse,json,os,sys,tempfile,time
from pathlib import Path
from phybench.tasks import get_task
from phybench.tasks.fruit_amino_acid_diagnosis import robot_free as api

def main():
 p=argparse.ArgumentParser();p.add_argument('--seeds',nargs='+',type=int,default=list(range(20)));p.add_argument('--name',default='reference-matrix');a=p.parse_args()
 out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);start=time.time();rows=[]
 record=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=start,seeds=a.seeds,mode='numeric and privileged display oracle, no pixels or model calls')
 path=out/(a.name+'-invocation.json');assert not path.exists();path.write_text(json.dumps(record,indent=2),encoding='utf8')
 for level in get_task('fruit_amino_acid_diagnosis').metadata['difficulties']:
  for visual in (False,True):
   for seed in a.seeds:
    with tempfile.TemporaryDirectory() as d:
     lab=(api.create_visual_lab if visual else api.create_lab)(seed=seed,difficulty=level,output_dir=d)
     api.reference_solve(lab);r=api.evaluate_episode(lab,lab.submitted_answer)
     row=dict(task=lab.task_id,version=r['version'],level=level,visual=visual,seed=seed,family=lab.truth()['family'],scientific=r['outcome']['scientific_result_correct'],success=r['passed'],valid=r['valid'],budget=r['outcome']['budget_compliant'],calls=r['diagnostics']['tool_requests'],errors=r['outcome']['errors'],anomalies=lab._model.anomalies,infra_error=None)
     rows.append(row)
     if not r['passed']:print('FAIL',level,seed,r['reason'],row,flush=True)
  (out/(a.name+'.json')).write_text(json.dumps(rows,indent=2),encoding='utf8');print(level,'completed',flush=True)
 code=0 if all(r['success'] for r in rows) else 1;record.update(exit_code=code,elapsed_seconds=time.time()-start);path.write_text(json.dumps(record,indent=2),encoding='utf8');print(dict(count=len(rows),successes=sum(r['success'] for r in rows),max_calls=max(r['calls'] for r in rows)),flush=True);return code
if __name__=='__main__':raise SystemExit(main())
