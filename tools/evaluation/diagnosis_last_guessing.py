"""Valid zero-assay textbook/random answers after a universal physical preparation."""
import json,os,sys,tempfile,time
from pathlib import Path
import numpy as np
from phybench.tasks import get_task
from phybench.tasks.fruit_amino_acid_diagnosis import robot_free as api

def main():
 start=time.time();rows=[];out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);record=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=start);p=out/'guessing-invocation.json';assert not p.exists();p.write_text(json.dumps(record,indent=2),encoding='utf8')
 for level in get_task('fruit_amino_acid_diagnosis').metadata['difficulties']:
  for mode in ('textbook','random'):
   results=[]
   for seed in range(200):
    rng=np.random.default_rng([seed,779031])
    with tempfile.TemporaryDirectory() as d:
     lab=api.create_lab(seed=seed,difficulty=level,output_dir=d);raw=lab.take_sample('fruit')['observation']['sample_id'];extract=lab.extract_sample(raw,'ultrasound')['observation']['extract_sample_id'];column=lab.condition_column(2.,'high_capacity')['observation']['column_id'];selected=lab.load_column(column,extract)['observation']['flowthrough_sample_id']
     diagnosis,n,eta,r,b,c,amount='baseline',100.,.97,.025,5.,0.,97.
     if mode=='random':
      diagnosis=str(rng.choice(['baseline','extraction_loss','unwanted_retention','matrix_suppression','nonlinear_matrix_response']));n=float(rng.uniform(92,108));eta=float(rng.uniform(.48,.98));r=float(rng.uniform(.015,.48));b=float(rng.uniform(4,6));c=float(rng.uniform(0,45));amount=float(rng.uniform(80,108))
     assert lab.submit(diagnosis,amount,selected,n,eta,r,[1.,b,c])['success'];v=api.evaluate_episode(lab,lab.submitted_answer);assert v['valid'];assert lab._model.acquisitions==0
     results.append(dict(seed=seed,passed=v['passed'],scientific=v['outcome']['scientific_result_correct']))
   rows.append(dict(task=lab.task_id,level=level,mode=mode,denominator=200,successes=sum(r['passed'] for r in results),policy='no peak or color acquisitions; shared blind guesses for paired levels; fixed ultrasound/acid/high-capacity product operations still physically execute',results=results));print(level,mode,rows[-1]['successes'],'/200',flush=True)
 (out/'guessing.json').write_text(json.dumps(rows,indent=2),encoding='utf8');record.update(exit_code=0,elapsed_seconds=time.time()-start);p.write_text(json.dumps(record,indent=2),encoding='utf8')
if __name__=='__main__':main()
