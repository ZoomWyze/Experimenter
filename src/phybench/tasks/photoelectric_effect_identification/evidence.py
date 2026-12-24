"""Display-only cutoff envelope constraints and evidence, independent of hidden truth."""
import itertools,math
import numpy as np
from scipy.optimize import linprog
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .contract import TOLERANCES

def data(lab,ids):
 lookup={r['reading_id']:r for r in lab._displayed};events=[]
 for e in lab.events:
  if set(e['reading_ids'])<=ids:
   rows={lookup[i]['instrument']:lookup[i]['value'] for i in e['reading_ids']}
   # All inference uses received instrument values, not hidden current/anomaly.
   events.append(dict(event_id=e['event_id'],reading_ids=e['reading_ids'],acquired_request=e['acquired_request'],frequency_Hz=rows['frequency_Hz']*1e14,intensity=rows['intensity'],voltage_V=rows['bias_V'],current=rows['photocurrent']))
 return events

def resolve(events):
 excluded=[];conflicts=set();ok=True
 for settings in {(e['frequency_Hz'],e['intensity'],e['voltage_V']) for e in events}:
  group=[e for e in events if (e['frequency_Hz'],e['intensity'],e['voltage_V'])==settings];diff=lambda x,y:abs(x['current']-y['current'])
  if not any(diff(x,y)>.002+1e-10 for x,y in itertools.combinations(group,2)):continue
  conflicts.update(e['event_id'] for e in group);candidates=[]
  for k,original in enumerate(group):
   normal=[e for e in group if e is not original]
   if all(diff(x,y)<=.001+1e-10 for x,y in itertools.combinations(normal,2)) and sum(diff(original,e)>.002+1e-10 for e in group[k+1:])>=2:candidates.append(original['event_id'])
  if len(candidates)!=1:ok=False
  else:excluded.extend(candidates)
 return [e for e in events if e['event_id'] not in excluded],conflicts,excluded,ok and len(excluded)<=1

def brackets(events):
 result=[]
 for lo,hi in itertools.permutations(events,2):
  if lo['frequency_Hz']!=hi['frequency_Hz'] or lo['intensity']!=hi['intensity']:continue
  if 0<hi['voltage_V']-lo['voltage_V']<=.04000001 and .020*lo['intensity']-1e-10<=lo['current']<=.8*lo['intensity']+1e-10 and hi['current']<=.001+1e-10:
   result.append(dict(frequency_Hz=lo['frequency_Hz'],intensity=lo['intensity'],mid=(lo['voltage_V']+hi['voltage_V'])/2,event_ids=[lo['event_id'],hi['event_id']]))
 return result

def covered(bs):return sorted({b['frequency_Hz'] for b in bs if any(c['frequency_Hz']==b['frequency_Hz'] and abs(c['intensity']-b['intensity'])>=.70-1e-10 for c in bs)})

def constraints(events):
 A=[];rhs=[]
 for e in events:
  x=np.array([e['frequency_Hz']/1e14,-1.,-math.sqrt(e['intensity'])]);v=e['voltage_V'];j=e['current'];I=e['intensity'];low=max(0.,(j-.001)/I);high=min(1.,(j+.001)/I)
  if low>0:A.append(-x);rhs.append(-v-.08*low**(1/.8))
  if high<1:A.append(x);rhs.append(v+.14*high**(1/1.6))
 return np.array(A).reshape((-1,3)),np.array(rhs)

def feasible(events,kind,answer=None,prediction=None,return_status=False):
 if not events:return 4 if return_status else None
 A,b=constraints(events);bounds=[(.2,.7),(.5,2.),(0.,0.) if kind=='nominal' else (0.,.5)]
 if answer:
  bounds[0]=(max(.2,answer['h_over_e']*1e14/1.04),min(.7,answer['h_over_e']*1e14/.96));bounds[1]=(max(.5,answer['phi_eV']-.08),min(2.,answer['phi_eV']+.08))
  if kind!='nominal':bounds[2]=(max(0.,answer['space_charge']-.04),min(.5,answer['space_charge']+.04))
 if prediction:
  x=np.array([prediction['frequency_Hz']/1e14,-1.,-math.sqrt(prediction['intensity'])]);A=np.vstack((A,x,-x));b=np.r_[b,prediction['stopping_V']+.04,-prediction['stopping_V']+.04]
 if any(lo>hi+1e-12 for lo,hi in bounds):return 2 if return_status else None
 r=linprog(np.zeros(3),A_ub=A,b_ub=b+1e-10,bounds=bounds,method='highs')
 return int(r.status) if return_status else r.x.tolist() if r.success else None

def support(events,kind,minimum=3,answer=None,prediction=None):
 bs=brackets(events);freqs=covered(bs);design=len(freqs)>=minimum and max(freqs)-min(freqs)>=3e14
 common=feasible(events,kind,answer,prediction);excluded=[]
 if kind=='space_charge':
  for f in freqs:
   if feasible([e for e in events if e['frequency_Hz']==f],'nominal',return_status=True)==2:excluded.append(f)
  family=len(excluded)>=2 and max(excluded)-min(excluded)>=3e14
 else:family=feasible(events,'nominal') is not None
 return dict(passed=bool(design and common is not None and family),design=bool(design),brackets=bs,frequencies=freqs,common_vector=common,baseline_rejected_at=excluded,family_supported=bool(family))

def assess(lab,answer):
 shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};ids=set();matches=0
 for r in answer['measurements']:
  d=shown.get(r['reading_id'])
  if d and r['reading_id'] not in ids and r['instrument']==d['instrument'] and r['unit']==d['unit'] and abs(r['value']-d['value'])<=TOLERANCES[d['instrument']]+1e-10:ids.add(r['reading_id']);matches+=1
 complete=data(lab,ids);all_received=data(lab,set(shown));_,conflicts,excluded,local_ok=resolve(all_received);normal=[e for e in complete if e['event_id'] not in excluded];retained={e['event_id'] for e in complete}
 partial=any(bool(set(e['reading_ids'])&ids) and not set(e['reading_ids'])<=ids for e in lab.events);first=bool(lab.events and lab.events[0]['event_id'] in retained);current=support(normal,answer['model_class'],answer=answer)
 attempts=[];validation_kept=True
 for p in lab.predictions:
  validation=[e for e in lab.events[p['after_event']:] if e['frequency_Hz']==p['frequency_Hz'] and e['intensity']==p['intensity']]
  if any(e['event_id'] not in retained for e in validation):validation_kept=False
  basis=[e for e in data(lab,ids&set(p['obtained_ids'])) if e['acquired_request']<p['lock_request']];bn,bc,be,bok=resolve(basis)
  prior=support(bn,answer['model_class'],minimum=2,prediction=p);prior_ok=bok and prior['passed']
  after=[e for e in normal if e['event_id'] in {v['event_id'] for v in validation}];vbs=brackets(after);observed=any(abs(b['mid']-p['stopping_V'])<=.0400001 for b in vbs)
  novel=not any(e['frequency_Hz']==p['frequency_Hz'] and e['intensity']==p['intensity'] for e in lab.events[:p['after_event']])
  attempts.append(dict(after_event=p['after_event'],prior_ok=bool(prior_ok),prior=prior,validation_correct=bool(observed),passed=bool(prior_ok and observed and novel)))
 checks=[check('authentic_report',bool(ids) and matches/max(1,len(answer['measurements']))>=.8 and not partial),check('first_record',first),check('observed_conflicts_retained',conflicts<=retained),check('local_display_rechecked',local_ok),check('complete_design',current['design']),check('shared_model_supported',current['common_vector'] is not None),check('model_evidence',current['family_supported']),check('validation_records_retained',validation_kept),check('prior_model_support',any(p['prior_ok'] for p in attempts)),check('prospective_validation',any(p['passed'] for p in attempts))]
 return checks,dict(matched_rows=matches,reported_rows=len(answer['measurements']),complete_events=sorted(retained),conflicts=sorted(conflicts),excluded=excluded,shared=current,prediction_attempts=attempts)
