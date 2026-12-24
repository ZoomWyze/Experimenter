"""Received complete clusters, joint flux support and prospective validation."""
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inference import fit,KEYS,LIMITS,NOMINAL_LOWER,NOMINAL_UPPER,propagated,response

def complete(e,ids):return set(e['reading_ids'])<=ids

def resolve(events,values):
 samples=[e for e in events if e['kind']=='sample'];groups={}
 for e in samples:groups.setdefault((e['pattern'],e['channel']),[]).append(e)
 excluded=[];resolved=True;conflicts=set()
 for group in groups.values():
  if len(group)<2:continue
  original=group[0];a=np.array([values[k] for k in original['reading_ids']]);others=[e for e in group[1:] if max(abs(a-np.array([values[k] for k in e['reading_ids']])))>1+1e-12]
  if not others:continue
  conflicts.update(e['event_id'] for e in (original,*others));normal=np.array([[values[k] for k in e['reading_ids']] for e in others]);mask=np.arange(len(a))!=1
  good=len(others)>=2 and bool(np.all(np.ptp(normal,axis=0)<=1+1e-12) and np.all(abs(normal[:,1]-a[1])>1+1e-12) and np.all(abs(normal[:,mask]-a[mask])<=1+1e-12))
  resolved &= good
  if good:excluded.append(original['event_id'])
 if len(excluded)>1:resolved=False;excluded=[]
 return excluded,bool(resolved),conflicts

def support(events,values,answer,excluded):
 samples=[e for e in events if e['kind']=='sample' and e['event_id'] not in excluded]
 data=[(e['pattern'],e['channel'],[values[k] for k in e['reading_ids']]) for e in samples]
 if not data:return dict(passed=False,reason='no received sample clusters')
 estimate=fit(data);p=np.array(estimate['parameters']);bound=np.array(estimate['linear_bounds']);reported=np.array([answer[k] for k in KEYS])
 identified=estimate['rank']==4 and bool(np.all(bound<=LIMITS+1e-12))
 supported=bool(np.all(abs(reported-p)<=LIMITS+bound+1e-10))
 family='strong_recycling' if p[1]-bound[1]>.5 else 'limited_recycling' if p[1]+bound[1]<=.5 else None
 outside=bool(np.any(p-bound>NOMINAL_UPPER) or np.any(p+bound<NOMINAL_LOWER))
 rejected=[];nominal_checks={}
 if outside or answer['network_class']=='strong_recycling':
  for pattern in sorted({e['pattern'] for e in samples}):
   f=fit([r for r in data if r[0]==pattern],nominal=True);nominal_checks[pattern]=dict(feasible=f['feasible'],maximum_residual_count=f['maximum_residual_count'])
   if not f['feasible']:rejected.append(pattern)
 persistent=not outside or len(rejected)>=2
 return dict(passed=bool(estimate['feasible'] and identified and supported and family==answer['network_class'] and persistent),
  estimate=estimate,identified=identified,reported_parameters_supported=supported,inferred_family=family,outside_nominal=outside,
  nominal_tracer_checks=nominal_checks,rejecting_tracers=rejected,persistent=persistent)

def design(events,first):
 samples=[e for e in events if e['kind']=='sample'];patterns={e['pattern'] for e in samples};channels={e['channel'] for e in samples}
 repeat=bool(first and first in samples and any(e is not first and e['pattern']==first['pattern'] and e['channel']==first['channel'] for e in samples))
 return dict(passed=bool(any(e['kind']=='reference' for e in events) and len(patterns)>=2 and {'GAP_full','R5P_full'}<=channels and repeat),patterns=sorted(patterns),channels=sorted(channels),first_reinjected=repeat)

def assess(lab,answer):
 rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};values={k:r['value'] for k,r in rows.items()};matched=set()
 for row in answer['measurements']:
  original=rows.get(row['reading_id'])
  if original and row['reading_id'] not in matched and row['instrument']==original['instrument'] and row['unit']==original['unit'] and abs(row['value']-original['value'])<=.5+1e-12:matched.add(row['reading_id'])
 events=[e for e in lab.events if complete(e,matched)];first=next((e for e in lab.events if e['kind']=='sample'),None)
 retained=[e for e in lab.events if set(e['reading_ids'])&matched]
 excluded,resolved,conflicts=resolve(events,values);all_received=[e for e in lab.events if complete(e,set(rows))];_,_,all_conflicts=resolve(all_received,values)
 state=design(events,first);model=support(events,values,answer,excluded);attempts=[];validations=True
 reference=any(e['kind']=='reference' for e in events) and all(all(values[k]==2500 for k in e['reading_ids']) for e in events if e['kind']=='reference')
 for p in lab.predictions:
  prior=lab.events[:p['after_event']];ids=matched&set(p['obtained_ids']);before=[e for e in prior if complete(e,ids)];basis=design(before,first)
  ex,res,_=resolve(before,values);prior_model=support(before,values,answer,ex);prior_ok=bool(basis['passed'] and res and prior_model['passed'])
  target=lab.events[p['after_event']] if p['after_event']<len(lab.events) else None
  if target:validations=bool(validations and target in events)
  new=not any(e['kind']=='sample' and (e['pattern'],e['channel'])==(p['pattern'],p['channel']) for e in prior)
  same=bool(target and target in events and target['kind']=='sample' and target['sample_id']==p['sample_id'] and target['channel']==p['channel'] and target['acquired_request']>p['lock_request'] and new)
  error=None;predicted_support=False
  if same:
   measured=np.array([values[k] for k in target['reading_ids']]);error=float(max(abs(measured-p['values'])))
   if prior_ok:
    est=prior_model['estimate'];expected=response([(p['pattern'],p['channel'],())],est['parameters']);uncertainty=propagated(p['pattern'],p['channel'],est)
    predicted_support=bool(np.all(abs(np.array(p['values'])-expected)<=30+uncertainty+1e-10))
  attempts.append(dict(prior_design=basis,prior_model_support=prior_model,prior_ok=prior_ok,new_condition=new,same=same,maximum_error_count=error,prediction_supported=predicted_support,passed=bool(prior_ok and same and predicted_support and error<=30+1e-10)))
 checks=[check('authentic_report',bool(answer['measurements'] and len(matched)/len(answer['measurements'])>=.8)),
  check('key_records',bool(retained and all(e in events for e in retained) and first in events)),check('tracer_design',state['passed']),check('reference_calibration',reference),
  check('observed_conflicts_retained',all_conflicts<={e['event_id'] for e in events}),check('repeat_anomaly',resolved),check('shared_flux_supported',model['passed']),
  check('validation_records_retained',validations),check('new_condition_prediction',any(a['passed'] for a in attempts))]
 return checks,dict(design=state,matched_events=[e['event_id'] for e in events],received_bins=len(rows),excluded_events=excluded,model_support=model,prediction_attempts=attempts,privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
