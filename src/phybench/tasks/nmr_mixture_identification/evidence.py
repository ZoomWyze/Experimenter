"""Evidence reads only received displays and public settings, never hidden model/truth."""
import copy,itertools
import numpy as np
from functools import lru_cache
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inference import fit_model,unique_networks,diffusion_intervals,signal

def data(lab,ids):
 lookup={r['reading_id']:r for r in lab._displayed}
 return [dict(e,values=[lookup[i]['value'] for i in e['reading_ids']]) for e in lab.events if set(e['reading_ids'])<=ids]

def resolve(events):
 samples=[e for e in events if e['kind']=='sample'];conflicts=set();excluded=[];valid=True
 for settings in {e['settings'] for e in samples}:
  group=[e for e in samples if e['settings']==settings]
  diff=lambda a,b:float(max(abs(x-y) for x,y in zip(a['values'],b['values'])))
  if not any(diff(a,b)>.2+1e-9 for a,b in itertools.combinations(group,2)):continue
  conflicts.update(e['event_id'] for e in group)
  candidates=[]
  for i,original in enumerate(group):
   normal=[e for e in group if e is not original];later=normal
   if len(later)>=2 and all(diff(a,b)<=.1+1e-9 for a,b in itertools.combinations(normal,2)) and sum(diff(original,e)>.2+1e-9 for e in later)>=2:candidates.append(original['event_id'])
  if len(candidates)!=1:valid=False
  else:excluded.extend(candidates)
 return [e for e in events if e['event_id'] not in excluded],conflicts,excluded,valid and len(excluded)<=1

def key(events,components,report):
 return (tuple((e['kind'],tuple(e['settings']),tuple(e['values'])) for e in events),tuple((tuple(c['windows']),tuple(tuple(x) for x in c['edges']),c['fraction'],c['diffusion']) for c in components),report)
@lru_cache(maxsize=64)
def cached_support(k):
 raw,rawc,report=k;events=[dict(kind=kind,settings=settings,values=values) for kind,settings,values in raw]
 cs=[dict(windows=list(g),edges=[list(e) for e in edges],fraction=f,diffusion=d) for g,edges,f,d in rawc]
 refs=[e for e in events if e['kind']=='reference'];calibration=bool(refs) and all(max(abs(x-1000) for x in e['values'])<=.05+1e-9 for e in refs)
 unique,alternatives=unique_networks(events,cs);intervals=diffusion_intervals(events,cs)
 fit=fit_model(events,cs,report_bounds=report)
 return dict(calibration=calibration,unique=unique,alternatives=alternatives,intervals=intervals,fit=fit)

def support(events,cs,family,report=False):
 s=copy.deepcopy(cached_support(key(events,cs,report)))
 s['family_supported']=bool(s['intervals'] and s['intervals'][family]);s['supported']=bool(s['calibration'] and s['unique'] and s['family_supported'] and s['fit']['supported'])
 return s

def summarize(s):
 if s is None:return None
 return {k:({x:v for x,v in value.items() if x!='t1'} if k=='fit' else value) for k,value in s.items()}

def assess(lab,answer):
 shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};ids=set();matches=0
 for r in answer['measurements']:
  d=shown.get(r['reading_id'])
  if d and d['reading_id'] not in ids and abs(d['value']-r['value'])<=.05+1e-9:ids.add(d['reading_id']);matches+=1
 authenticity=bool(ids) and matches/max(1,len(answer['measurements']))>=.8
 complete=data(lab,ids);received_events=data(lab,set(shown));retained={e['event_id'] for e in complete};normal,conflicts,excluded,local_ok=resolve(received_events)
 complete_normal=[e for e in complete if e['event_id'] not in excluded]
 partial=any(bool(set(e['reading_ids'])&ids) and not set(e['reading_ids'])<=ids for e in lab.events)
 first=next((e for e in lab.events if e['kind']=='sample'),None)
 first_kept=bool(first and first['event_id'] in retained)
 first_repeat=bool(first and sum(e['kind']=='sample' and e['settings']==first['settings'] for e in complete_normal)>=2)
 cs=sorted(answer['components'],key=lambda c:sorted(c['windows']));current=None
 try:current=support(complete_normal,cs,answer['diffusion_family'],report=True)
 except (ValueError,IndexError,TypeError,np.linalg.LinAlgError):pass
 attempts=[];all_validations=True
 for p in lab.predictions:
  index=p['after_event'];validation=lab.events[index] if index<len(lab.events) else None
  if validation and validation['event_id'] not in retained:all_validations=False
  basis=data(lab,ids&set(p['obtained_ids']));basis=[e for e in basis if e['acquired_request']<p['lock_request']]
  bn,bc,be,bok=resolve(basis);prior=None;consistent=False;prior_ok=False
  try:
   prior=support(bn,cs,answer['diffusion_family'])
   prior_first=bool(first and first['event_id'] in {e['event_id'] for e in basis})
   prior_repeated=bool(first and sum(e['kind']=='sample' and e['settings']==first['settings'] for e in bn)>=2)
   prior_ok=bok and prior_first and prior_repeated and prior['supported']
   a,t,b,d=p['settings']
   recovery_ok=d<0 or len({e['settings'][3] for e in bn if e['kind']=='sample' and e['settings'][0]==a and e['settings'][3]>=0})>=2
   predicted=signal(prior['fit']['components'],p['settings'],prior['fit'].get('t1',{}))
   consistent=recovery_ok and max(abs(predicted-np.array(p['values'])))<=2+1e-9
  except (ValueError,IndexError,KeyError,TypeError,np.linalg.LinAlgError):pass
  event=next((e for e in complete if validation and e['event_id']==validation['event_id']),None)
  novel=not any(e['kind']=='sample' and e['settings']==p['settings'] for e in lab.events[:index])
  observed=bool(event and event['kind']=='sample' and event['settings']==p['settings'] and novel and max(abs(np.array(event['values'])-p['values']))<=2+1e-9)
  attempts.append(dict(after_event=index,prior_supported=bool(prior_ok),prior_model_consistent=bool(consistent),validation_correct=observed,passed=bool(prior_ok and consistent and observed),prior=summarize(prior)))
 checks=[check('authentic_report',authenticity and not partial),check('first_record',first_kept),check('observed_conflicts_retained',conflicts<=retained),check('local_display_rechecked',local_ok and first_repeat),check('spin_design',bool(current and current['unique'])),check('shared_model_supported',bool(current and current['fit']['supported'])),check('repeated_diffusion_support',bool(current and current['calibration'] and current['family_supported'])),check('validation_records_retained',all_validations),check('new_condition_prediction',any(p['passed'] for p in attempts))]
 return checks,dict(matched_rows=matches,reported_rows=len(answer['measurements']),matched_events=sorted(retained),conflicts=sorted(conflicts),excluded=excluded,shared=summarize(current),prediction_attempts=attempts)
