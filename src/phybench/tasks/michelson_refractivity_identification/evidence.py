"""Received complete P/T/N records and independent prospective model tests."""
import numpy as np
from scipy.optimize import lsq_linear,linprog
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .contract import TOLERANCES
SCALE=.04/632.8e-9

def basis(rows):return np.array([[(r['pressure_kpa']/100)*293.15/(273.15+r['temperature_c']),(r['pressure_kpa']/100)**2] for r in rows])
def count(r):return r['fringe_count']*(273.15+r['temperature_c'])/293.15

def resolve(rows):
 groups={}
 for r in rows:groups.setdefault((r['pressure_kpa'],r['direction']),[]).append(r)
 excluded=[];resolved=True;conflicts=set()
 for group in groups.values():
  if len(group)<2:continue
  conflicting=[r for r in group if any(abs(count(r)-count(q))>.20+1e-12 for q in group)]
  if not conflicting:continue
  conflicts.update(r['reading_id'] for r in conflicting);candidates=[]
  for i,a in enumerate(group):
   others=[r for r in group[i+1:] if abs(count(r)-count(a))>.20+1e-12];rest=[r for r in group if r is not a]
   if len(others)>=2 and max(count(r) for r in rest)-min(count(r) for r in rest)<=.15+1e-12:candidates.append(a)
  good=len(candidates)==1;resolved &=good
  if good:excluded.append(candidates[0]['reading_id'])
 if len(excluded)>1:resolved=False;excluded=[]
 return excluded,bool(resolved),conflicts

def support(rows,claim,excluded):
 clean=[r for r in rows if r['reading_id'] not in excluded]
 if not clean:return dict(passed=False,reason='no received support')
 x=basis(clean);y=np.array([r['fringe_count'] for r in clean]);family=claim['model_class'];active=1 if family=='linear' else 2
 a=x[:,:active];lo=np.array([SCALE*1e-4,-4.])[:active];hi=np.array([SCALE*8e-4,4.])[:active]
 fit=lsq_linear(a,y,bounds=(lo,hi),tol=1e-12);p=fit.x;rr=a@p-y
 if max(abs(rr))>.15:
  feasible=linprog(np.zeros(active),A_ub=np.r_[a,-a],b_ub=np.r_[y+.15,-y+.15],bounds=list(zip(lo,hi)),method='highs')
  if feasible.success:p=feasible.x;rr=a@p-y
 inverse=np.linalg.pinv(a);bound=np.sum(abs(inverse),axis=1)*.005;estimate=[float(p[0]/SCALE),float(p[1]) if active==2 else 0.];bounds=[float(bound[0]/SCALE),float(bound[1]) if active==2 else 0.]
 supported=abs(claim['coefficient']-estimate[0])<=.05*abs(estimate[0])+bounds[0]*1.05+1e-12 and abs(claim['window_term']-estimate[1])<=.35+bounds[1]+1e-12
 # Normal acquisition noise is larger than quantization. Check whether any
 # vector fitting every observed residual also supports the allowed report.
 report_lo=np.array([(claim['coefficient']-bounds[0]*1.05)/1.05*SCALE,claim['window_term']-.35-bounds[1]])[:active]
 report_hi=np.array([(claim['coefficient']+bounds[0]*1.05)/.95*SCALE,claim['window_term']+.35+bounds[1]])[:active]
 intersect_lo=np.maximum(lo,report_lo);intersect_hi=np.minimum(hi,report_hi)
 if np.all(intersect_lo<=intersect_hi):
  joint=linprog(np.zeros(active),A_ub=np.r_[a,-a],b_ub=np.r_[y+.15,-y+.15],bounds=list(zip(intersect_lo,intersect_hi)),method='highs')
  supported=bool(joint.success)
 else:supported=False
 linear=linprog(np.zeros(1),A_ub=np.r_[x[:,:1],-x[:,:1]],b_ub=np.r_[y+.15,-y+.15],bounds=[(SCALE*1e-4,SCALE*8e-4)],method='highs')
 curved=[]
 if active==2:
  for pressure in sorted({r['pressure_kpa'] for r in clean}):
   group=[r for r in clean if r['pressure_kpa']==pressure];deviations=[r['fringe_count']-basis([r])[0,0]*p[0] for r in group]
   if len(group)>=2 and all(d*p[1]>0 and abs(d)>.15 for d in deviations):curved.append(pressure)
 persistent=active==1 or not linear.success and len(curved)>=3
 classification='outside_nominal' if estimate[0]>4e-4 else 'within_nominal'
 return dict(passed=bool(max(abs(rr))<=.15+1e-10 and np.linalg.matrix_rank(a)==active and supported and persistent and classification==claim['classification']),
  estimate=estimate,half_division_sensitivity=bounds,maximum_residual=float(max(abs(rr))),rank=int(np.linalg.matrix_rank(a)),reported_supported=bool(supported),linear_feasible=bool(linear.success),confirmed_curvature_pressures=curved,persistent=bool(persistent))

def design(rows):
 pressures={r['pressure_kpa'] for r in rows};paired=any(a['pressure_kpa']==b['pressure_kpa'] and a['direction']!=b['direction'] for a in rows for b in rows)
 return dict(passed=bool(len(pressures)>=3 and max(pressures)-min(pressures)>=20 and paired),pressures=sorted(pressures),direction_pair=paired)

def assess(lab,answer):
 rows=[r for r in lab._displayed if received(lab,r['reading_id'])];lookup={r['reading_id']:r for r in rows};matched=set()
 for r in answer['measurements']:
  original=lookup.get(r['reading_id'])
  if original and r['reading_id'] not in matched and r['instrument']==original['instrument'] and r['direction']==original['direction'] and all(abs(r[k]-original[k])<=v+1e-12 for k,v in TOLERANCES.items()):matched.add(r['reading_id'])
 retained=[r for r in rows if r['reading_id'] in matched];excluded,resolved,_=resolve(retained);_,_,conflicts=resolve(rows);state=design(retained);model=support(retained,answer,excluded);attempts=[];validations=True
 for lock in lab.predictions:
  prior=lab._displayed[:lock['after_reading']];before=[r for r in prior if r['reading_id'] in matched and r['reading_id'] in lock['obtained_ids']];ex,res,_=resolve(before);basis_state=design(before);prior_model=support(before,lock,ex);prior_ok=bool(basis_state['passed'] and res and prior_model['passed'])
  targets=lab._displayed[lock['after_reading']:lock['after_reading']+2];validations &=all(r['reading_id'] in matched for r in targets);checks=[]
  for target in lock['targets']:
   samples=[r for r in targets if r['pressure_kpa']==target['pressure_kpa']];first=samples[0] if samples else None
   moves=bool(first and any(e['type']=='tool_call' and e['name']=='set_pressure' and lock['lock_sequence']<e['sequence']<first['sequence'] and round(e['arguments']['kpa'],1)==target['pressure_kpa'] for e in lab.transcript))
   supported=False
   if prior_ok:
    hypothetical=dict(pressure_kpa=target['pressure_kpa'],temperature_c=target['temperature_c']);expected=float(basis([hypothetical])[0]@np.array([prior_model['estimate'][0]*SCALE,prior_model['estimate'][1]]));uncertainty=float(abs(basis([hypothetical])[0])@np.array([prior_model['half_division_sensitivity'][0]*SCALE,prior_model['half_division_sensitivity'][1]]));supported=abs(expected-target['fringe_count'])<=.15+uncertainty+1e-10
   passed=bool(first and first['reading_id'] in matched and first['acquired_request']>lock['lock_request'] and moves and abs(first['fringe_count']-target['fringe_count'])<=.15+1e-10 and abs(first['temperature_c']-target['temperature_c'])<=.2+1e-10 and supported)
   checks.append(dict(pressure_kpa=target['pressure_kpa'],target=target['fringe_count'],passed=passed,prediction_supported=bool(supported),first_reading_id=first['reading_id'] if first else None))
  attempts.append(dict(prior_design=basis_state,prior_model_support=prior_model,prior_ok=prior_ok,targets=checks,passed=bool(prior_ok and len(targets)==2 and all(c['passed'] for c in checks))))
 checks=[check('authentic_report',bool(answer['measurements'] and len(matched)/len(answer['measurements'])>=.8)),check('first_record',bool(lab._displayed and lab._displayed[0]['reading_id'] in matched)),check('pressure_design',state['passed']),check('observed_conflicts_retained',conflicts<=matched),check('local_display_rechecked',resolved),check('shared_model_supported',model['passed']),check('validation_records_retained',bool(validations)),check('pressure_sweep_and_prediction',any(a['passed'] for a in attempts))]
 return checks,dict(design=state,model_support=model,prediction_attempts=attempts,excluded_readings=excluded,received_records=len(rows),matched_records=sorted(matched),privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
