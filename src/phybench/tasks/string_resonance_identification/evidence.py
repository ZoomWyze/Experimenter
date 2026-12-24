"""Full received profiles, calibrated controls, modal brackets and feasible common density."""
import copy,itertools
from functools import lru_cache
import numpy as np
from scipy.optimize import least_squares,minimize
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .contract import TOLERANCES
from .model import PROFILE_X,response
from .evaluator import modal_amplitudes
BASIS=np.sin(np.pi*np.outer(PROFILE_X,np.arange(1,7)))
KEYS=('length','force','frequency','drive')
def same(a,b):return all(a[k]==b[k] for k in KEYS)
def records(lab,ids):
 lookup={r['reading_id']:r for r in lab._displayed};out=[]
 for record in lab.records:
  if set(record['ids'])<=ids:
   r={k:copy.deepcopy(v) for k,v in record.items() if k not in ('y0','y90')};rows=[lookup[i] for i in r['ids']];r.update(y0=[x['value'] for x in rows[3:28]],y90=[x['value'] for x in rows[28:53]],meters=[x['value'] for x in rows[:3]]);out.append(r)
 return out

def resolve(rows):
 excluded=[];conflicts=set();valid=True
 for setting in {tuple(r[k] for k in KEYS) for r in rows}:
  group=[r for r in rows if tuple(r[k] for k in KEYS)==setting]
  if not any(abs(a['meters'][0]-b['meters'][0])>.2+1e-8 for a,b in itertools.combinations(group,2)):continue
  conflicts.update(r['sample_id'] for r in group);choices=[]
  for j,old in enumerate(group):
   rest=group[:j]+group[j+1:]
   if sum(abs(old['meters'][0]-x['meters'][0])>.2+1e-8 for x in group[j+1:])>=2 and all(abs(a['meters'][0]-b['meters'][0])<=.2+1e-8 for a,b in itertools.combinations(rest,2)):choices.append(old['sample_id'])
  if len(choices)==1:excluded.extend(choices)
  else:valid=False
 return [r for r in rows if r['sample_id'] not in excluded],conflicts,excluded,valid and len(excluded)<=1

def brackets(rows):
 result=[]
 for mid in rows:
  amps=np.abs(modal_amplitudes(mid));mode=int(np.argmax(amps))+1
  if mode not in (1,2):continue
  common=[r for r in rows if all(r[k]==mid[k] for k in ('length','force','drive'))]
  lower=[r for r in common if .03-1e-10<=1-r['frequency']/mid['frequency']<=.08+1e-10 and abs(modal_amplitudes(r)[mode-1])<amps[mode-1]]
  upper=[r for r in common if .03-1e-10<=r['frequency']/mid['frequency']-1<=.08+1e-10 and abs(modal_amplitudes(r)[mode-1])<amps[mode-1]]
  if lower and upper:result.append((mid,mode,lower,upper))
 return result

def design(peaks):
 conditions={(r['length'],r['force'],n) for r,n,lo,hi in peaks}
 return bool(len(conditions)>=4 and {n for L,F,n in conditions}=={1,2} and max((L for L,F,n in conditions),default=0)-min((L for L,F,n in conditions),default=0)>=.1-1e-9 and max((F for L,F,n in conditions),default=0)-min((F for L,F,n in conditions),default=0)>=1-1e-9)

def departure(peaks,classification):
 if classification=='within_nominal':return True
 conditions={}
 for r,n,lo,hi in peaks:
  mu=r['force']/(2*r['length']*r['frequency']/n)**2;interval=(mu*.975**2,mu*1.025**2)
  if interval[1]<.001 or interval[0]>.002:conditions[(r['length'],r['force'])]=interval
 return len(conditions)>=2

@lru_cache(maxsize=512)
def witness(data,lower,upper):
 if lower>upper or not data:return None
 F=np.array([r[0] for r in data]);L=np.array([r[1] for r in data]);freq=np.array([r[2] for r in data]);drive=np.array([r[3] for r in data]);observed=np.array([r[4:] for r in data])
 def residual(p):
  mu,z=p;fund=np.sqrt(F/mu)/(2*L);ratio=freq/fund;mode=np.arange(1,7)
  q=drive[:,None]*np.sin(mode*np.pi*.12)/(mode**2-ratio[:,None]**2+2j*z*mode*ratio[:,None]);shape=q@BASIS.T;pred=np.concatenate([shape.real,-shape.imag],axis=1);pred[:,[0,24,25,49]]=0
  return (pred-observed).ravel()
 starts=[np.sqrt(lower*upper)]
 for start in starts:
  fit=least_squares(residual,[start,.04],bounds=([lower,.035],[upper,.045]),x_scale=[.002,.04],xtol=1e-11,ftol=1e-11,gtol=1e-10,max_nfev=100)
  candidate=fit.x;error=float(np.max(np.abs(residual(candidate))))
  if error>.018+1e-7:
   def unpack(x):return np.array([x[0]/1000,x[1]])
   def constraints(x):
    r=residual(unpack(x));return np.r_[x[2]-r,x[2]+r]
   minimax=minimize(lambda x:x[2],[candidate[0]*1000,candidate[1],error],method='SLSQP',bounds=[(lower*1000,upper*1000),(.035,.045),(0,None)],constraints=[dict(type='ineq',fun=constraints)],options=dict(ftol=1e-12,maxiter=150))
   candidate=unpack(minimax.x);error=float(np.max(np.abs(residual(candidate))))
  if error<=.018+1e-7:return dict(mu_kg_m=float(candidate[0]),zeta=float(candidate[1]),maximum_displacement_residual_mm=error,limitation='bounded least-squares/minimax feasible witness, not global uniqueness')
 return None

def support(rows,answer):
 if not rows:return None
 mu=answer['linear_density_kg_m'];lo=max(.0001,mu/1.05);hi=min(.02,mu/.95)
 if answer['nominal_consistency']=='within_nominal':lo=max(lo,.001);hi=min(hi,.002)
 return witness(tuple((r['force'],r['length'],r['frequency'],r['drive'],*r['y0'],*r['y90']) for r in rows),lo,hi)

def assess(lab,answer):
 shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};ids=set();matches=0
 for row in answer['measurements']:
  d=shown.get(row['reading_id'])
  if d and row['reading_id'] not in ids and row['instrument']==d['instrument'] and row['unit']==d['unit'] and abs(row['value']-d['value'])<=TOLERANCES[d['instrument']]+1e-10:ids.add(row['reading_id']);matches+=1
 rows=records(lab,ids);all_rows=records(lab,set(shown));normal,conflicts,excluded,ok=resolve(all_rows);peaks=brackets(normal);retained={r['sample_id'] for r in rows};first=lab.records[0] if lab.records else None
 partial=any(bool(set(r['ids'])&ids) and not set(r['ids'])<=ids for r in lab.records)
 meters=all(abs(r['meters'][0]-r['frequency'])<=.1+1e-8 and abs(r['meters'][1]-r['force'])<=.01+1e-8 and abs(r['meters'][2]-r['length'])<=.001+1e-8 for r in normal)
 repeated=bool(first and first['sample_id'] in retained and any(r['sample_id']!=first['sample_id'] and same(r,first) for r in rows))
 linearity=False;returned=False;controls=set()
 for peak,mode,lo,hi in peaks:
  group=sorted([r for r in rows if all(r[k]==peak[k] for k in ('length','force','frequency'))],key=lambda r:r['sequence'])
  for a in group:
   qa=modal_amplitudes(a)[mode-1]
   if abs(qa)<.2:continue
   for b in group:
    if b['sequence']<=a['sequence'] or max(a['drive'],b['drive'])/min(a['drive'],b['drive'])<1.8:continue
    if abs(modal_amplitudes(b)[mode-1]/b['drive']-qa/a['drive'])/abs(qa/a['drive'])>.05:continue
    for c in group:
     if c['sequence']>b['sequence'] and c['drive']==a['drive'] and abs(modal_amplitudes(c)[mode-1]-qa)/abs(qa)<=.05:linearity=True;controls.update((a['sample_id'],b['sample_id'],c['sample_id']))
   for c in group:
    if c['sequence']>a['sequence'] and c['drive']==a['drive'] and abs(modal_amplitudes(c)[mode-1]-qa)/abs(qa)<=.05 and any(a['sequence']<other['sequence']<c['sequence'] and (other['length'],other['force'])!=(a['length'],a['force']) for other in rows):returned=True;controls.update((a['sample_id'],c['sample_id']))
 selected_peaks=brackets([r for r in normal if r['sample_id'] in retained]);attempts=[];validations=set()
 for p in lab.predictions:
  target=[r for r in lab.records if (r['length'],r['force'])==(p['length_m'],p['tension_n'])];validations.update(r['sample_id'] for r in target)
  basis=records(lab,ids&set(p['obtained_ids']));basis=[r for r in basis if r['sequence']<p['sequence']];bn,bc,be,bok=resolve(basis);bp=brackets(bn)
  prior=bool(bok and len({(r['length'],r['force'],n) for r,n,lo,hi in bp})>=3 and support(basis,answer) and departure(bp,answer['nominal_consistency']))
  accurate=any((r['length'],r['force'])==(p['length_m'],p['tension_n']) and r['sequence']>p['sequence'] and n==p['mode'] and abs(p['frequency_hz']/r['frequency']-1)<=.03+1e-10 for r,n,lo,hi in selected_peaks)
  attempts.append(dict(length=p['length_m'],force=p['tension_n'],prior_ok=prior,prediction_correct=accurate,passed=prior and accurate))
 required=conflicts|validations|({first['sample_id']} if first else set());common=support(all_rows,answer) if ok else None
 incomplete=[r for r in lab.records if not set(r['ids'])<=ids]
 checks=[check('authentic_report',bool(ids) and matches/max(1,len(answer['measurements']))>=.8 and not partial),check('key_records',required<=retained),check('independent_reacquisition',repeated),check('display_rechecked',ok and meters),check('mode_brackets',design(selected_peaks)),check('common_density_model',common is not None),check('persistent_departure',departure(peaks,answer['nominal_consistency'])),check('linear_drive_cycle',linearity),check('return_reproducibility',returned),check('prior_model_support',any(p['prior_ok'] for p in attempts)),check('predict_unused_condition',any(p['passed'] for p in attempts))]
 return checks,dict(support=common,excluded=excluded,conflicts=sorted(conflicts),prediction_attempts=attempts,bracket_conditions=sorted({(r['length'],r['force'],n) for r,n,lo,hi in selected_peaks}),acquisition_coverage=dict(acquired=len(lab.records),complete=len(rows),incomplete_sample_ids=[r['sample_id'] for r in incomplete],incomplete_records=[dict(sample_id=r['sample_id'],unmatched_readings=[{k:p[k] for k in ('reading_id','instrument','x_fraction') if k in p} for p in lab._displayed if p['reading_id'] in set(r['ids'])-ids]) for r in incomplete]))
