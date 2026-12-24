"""Global exclusion of every shared positive-beta baseline, no candidate evidence gates."""
import json,os,sys,tempfile,time
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from phybench.tasks.fruit_amino_acid_diagnosis import robot_free as api

def certificate(seed,level):
 with tempfile.TemporaryDirectory() as d:
  lab=api.create_lab(seed=seed,difficulty=level,output_dir=d)
  s=lab.take_sample('fruit')['observation']['sample_id'];s=lab.extract_sample(s,'shake')['observation']['extract_sample_id'];rows=[];v=5.
  for desired,spike in [(5.,0),(7.,0),(10.,0),(15.,0),(20.,0),(20.5,20)]:
   if spike:
    standard=lab.take_sample('certified_standard')['observation']['sample_id'];lab.transfer_standard(s,standard)
   elif desired>v:lab.dilute_sample(s,round(desired-v,1))
   v=desired
   for repeat in range(5):
    event=lab._model.acquisitions;lab.measure_peak(s);sample=lab.samples[s]
    exact=12+800*sample['amount']/sample['volume']*lab._model.response_factor(sample['pigment'],sample['volume'])
    rows.append(dict(volume=v,spike=spike,display=lab._displayed[-1]['value'],repeat=repeat,event=event,anomaly=event in lab._model.anomalies,corrected_prediction=exact))
  normal=[r for r in rows if not r['anomaly']];V=np.array([r['volume'] for r in normal]);spike=np.array([r['spike'] for r in normal]);Y=np.array([r['display']-12 for r in normal])
  # (Y-d)*(V+B) <= 800*(A+spike) <= (Y+d)*(V+B).
  # A and B are shared, nonnegative and unbounded. Each feasibility problem is global LP.
  def feasible(delta):
   return linprog([0.,0.],A_ub=np.r_[np.c_[-np.ones(len(Y))*800,Y-delta],np.c_[np.ones(len(Y))*800,-Y-delta]],
      b_ub=np.r_[800*spike-(Y-delta)*V,(Y+delta)*V-800*spike],bounds=[(0,None),(0,None)],method='highs').success
  lo,hi=0.,10000.
  assert feasible(hi)
  for _ in range(45):
   mid=(lo+hi)/2
   if feasible(mid):hi=mid
   else:lo=mid
  return dict(task=lab.task_id,level=level,seed=seed,baseline_minimax_error=hi,baseline_gate=.5,baseline_units='area units',
      baseline_family='all shared nonnegative native amount A and matrix term B=beta*G, without sampling bounds; globally solved linear feasibility with binary search in peak error',
      independent_probe_events=rows,probe_calls=lab._calls,corrected_normal_prediction_error=max(abs(r['display']-r['corrected_prediction']) for r in normal),normal_quantization_halfwidth=.5)

def main():
 out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);start=time.time();record=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=start);p=out/'science-invocation.json';assert not p.exists();p.write_text(json.dumps(record,indent=2),encoding='utf8');rows=[]
 matrix=json.loads((out/'reference-matrix.json').read_text())+json.loads((out/'independent-matrix.json').read_text())
 for level in ('L3','L4'):
  for seed in list(range(20))+[71,137,503,917]:
   r=certificate(seed,level);reference=next(x for x in matrix if x['level']==level and x['seed']==seed and not x['visual']);r.update(reference_success=reference['success'],corrected_domain_error=reference['errors']['matrix_relative'],corrected_gate=.08,candidate_evidence_gate=False);rows.append(r)
  print(level,'science completed',flush=True)
 (out/'science-matrix.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
 assert all(r['reference_success'] and r['baseline_minimax_error']>.5 and r['corrected_domain_error']<=.08 and r['corrected_normal_prediction_error']<=.5+1e-8 for r in rows)
 record.update(exit_code=0,elapsed_seconds=time.time()-start);p.write_text(json.dumps(record,indent=2),encoding='utf8');print('science',len(rows),'minimum baseline error',min(r['baseline_minimax_error'] for r in rows))
if __name__=='__main__':main()
