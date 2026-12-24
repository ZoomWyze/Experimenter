"""Complete received histories, local anomaly controls and prospective support."""
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inference import fit,prediction,RELATIVE
TOLERANCES=dict(pressure=.005,feed_flow=.05,feed_conductivity=.0005,permeate_conductivity=.0005,collection_mass=.0005,collection_time=.005)

def complete(e,ids):return set(e['ids'])<=ids

def resolve(events,values):
 groups={}
 for e in events:
  if e['start_time']==0:groups.setdefault(tuple(sorted(e['condition'].items())),[]).append(e)
 excluded=[];resolved=True;conflicts=set();div=np.array(list(TOLERANCES.values()))*2
 for group in groups.values():
  if len(group)<2:continue
  first=group[0];a=np.array([values[k] for k in first['ids']]);others=[e for e in group[1:] if np.any(abs(a-np.array([values[k] for k in e['ids']]))>div+1e-12)]
  if not others:continue
  conflicts.update(e['index'] for e in (first,*others));normal=np.array([[values[k] for k in e['ids']] for e in others]);mask=np.arange(6)!=3
  good=len({e['coupon'] for e in others})>=2 and bool(np.all(np.ptp(normal,axis=0)<=div+1e-12) and np.all(abs(normal[:,3]-a[3])>.001+1e-12) and np.all(abs(normal[:,mask]-a[mask])<=div[mask]+1e-12))
  resolved &=good
  if good:excluded.append(first['index'])
 if len(excluded)>1:resolved=False;excluded=[]
 return excluded,bool(resolved),conflicts

def data_for(events,values,excluded):return [(e['coupon'],e['condition'],[values[e['ids'][4]],values[e['ids'][3]]],e['index'] not in excluded) for e in events]

def full_history(events,all_events):return all(p in events for e in events for p in all_events if p['coupon']==e['coupon'] and p['index']<=e['index'])

def design(events,all_events):
 first=all_events[0] if all_events else None;fresh=[e for e in events if e['start_time']==0]
 repeat=bool(first and first in events and any(e['coupon']!=first['coupon'] and e['condition']==first['condition'] for e in fresh))
 def zero(e):return e['start_time']==0 or all(p in events and p['condition']['pressure']<=8 for p in all_events if p['coupon']==e['coupon'] and p['index']<=e['index'])
 water=any(e['condition']['feed']==0 and e['condition']['pressure']<=8 and zero(e) for e in events)
 salt=[e for e in events if e['condition']['feed']>=10 and zero(e)]
 contrast=any(a['condition']['crossflow']!=b['condition']['crossflow'] and all(a['condition'][k]==b['condition'][k] for k in ('feed','pressure','duration')) for a in salt for b in salt)
 chains=[[e for e in events if e['coupon']==c] for c in sorted({e['coupon'] for e in events})]
 chains=[c for c in chains if len(c)>=3 and full_history(c,all_events) and max(e['condition']['pressure'] for e in c)-min(e['condition']['pressure'] for e in c)>=4]
 return dict(passed=bool(repeat and water and contrast and chains and full_history(events,all_events)),first_repeat=repeat,water=water,flow_contrast=contrast,pressure_chains=[[e['index'] for e in c] for c in chains],complete_histories=full_history(events,all_events))

def support(events,all_events,values,claim,excluded):
 if not events or not any(e['index'] not in excluded for e in events) or not full_history(events,all_events):return dict(passed=False,reason='no complete coupon history')
 data=data_for(events,values,excluded);fits={family:fit(data,family) for family in ('stationary','history_dependent')};family=claim['mechanism'];estimate=fits[family]
 p=np.array(estimate['parameters']);bound=np.array(estimate['linear_bounds']);reported=np.array(claim['parameters']);active=estimate['active']
 identified=estimate['rank']==active and bool(np.all(bound[:active]<=RELATIVE[:active]*abs(p[:active])+1e-12))
 supported=bool(np.all(abs(reported-p)<=RELATIVE*abs(p)+bound*(1+RELATIVE)+1e-10))
 if family=='stationary':supported &=bool(np.all(reported[3:]==0))
 unique=fits[family]['feasible'] and not fits['history_dependent' if family=='stationary' else 'stationary']['feasible']
 chains=design(events,all_events)['pressure_chains'];rejecting=[]
 if family=='history_dependent':
  for indices in chains:
   chain=[e for e in events if e['index'] in indices];candidate=fit(data_for(chain,values,excluded),'stationary')
   if not candidate['feasible']:rejecting.append(indices)
 persistent=family=='stationary' or len(rejecting)>=2
 return dict(passed=bool(unique and identified and supported and persistent),estimate=estimate,candidate_fits=fits,unique_local_family=bool(unique),identified=identified,reported_parameters_supported=bool(supported),rejecting_histories=rejecting,persistent=persistent)

def assess(lab,answer):
 rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};values={k:r['value'] for k,r in rows.items()};matched=set()
 for r in answer['measurements']:
  original=rows.get(r['reading_id'])
  if original and r['reading_id'] not in matched and r['instrument']==original['instrument'] and r['unit']==original['unit'] and abs(r['value']-original['value'])<=TOLERANCES[r['instrument']]+1e-12:matched.add(r['reading_id'])
 events=[e for e in lab.events if complete(e,matched)];used=[e for e in lab.events if set(e['ids'])&matched];received_events=[e for e in lab.events if complete(e,set(rows))]
 excluded,resolved,_=resolve(events,values);_,_,conflicts=resolve(received_events,values);state=design(events,lab.events);model=support(events,lab.events,values,lab.lock,excluded)
 attempts=[];retained=True
 for lock in lab.predictions:
  prior=lab.events[:lock['event_count']];ids=matched&set(lock['obtained_ids']);before=[e for e in prior if complete(e,ids)];basis=design(before,prior);ex,res,_=resolve(before,values);prior_model=support(before,prior,values,lock,ex);prior_ok=bool(basis['passed'] and res and prior_model['passed'])
  targets=lab.events[lock['event_count']:lock['event_count']+2];retained &=all(e in events for e in targets)
  same=len(targets)==2 and all(e in events for e in targets) and targets[0]['coupon']>lock['coupon_at_lock'] and targets[0]['start_time']==0 and targets[0]['coupon']==targets[1]['coupon'] and all(e['condition']==c and e['acquired_request']>lock['lock_request'] for e,c in zip(targets,lock['validation_conditions']))
  error=None;prediction_supported=False
  if same:
   measured=np.array([values[e['ids'][i]] for e in targets for i in (4,3)]);tol=np.array([.08,.01,.08,.01]);error=float(max(abs(measured-lock['predictions'])/tol))
   if prior_ok:
    expected,uncertainty=prediction(prior_model['estimate'],lock['validation_conditions']);prediction_supported=bool(np.all(abs(np.array(lock['predictions'])-expected)<=tol+uncertainty+1e-10))
  attempts.append(dict(prior_design=basis,prior_model_support=prior_model,prior_ok=prior_ok,matching_validation=bool(same),maximum_normalized_error=error,prediction_supported=prediction_supported,passed=bool(prior_ok and same and prediction_supported and error<=1+1e-10)))
 checks=[check('authentic_report',bool(answer['measurements'] and len(matched)/len(answer['measurements'])>=.8)),check('complete_used_events',bool(used and all(e in events for e in used))),check('transport_design',state['passed']),check('observed_conflicts_retained',conflicts<={e['index'] for e in events}),check('independent_repeat',resolved and state['first_repeat']),check('shared_history_supported',model['passed']),check('validation_records_retained',bool(retained)),check('prospective_validation',any(a['passed'] for a in attempts))]
 return checks,dict(design=state,model_support=model,prediction_attempts=attempts,excluded_events=excluded,matched_events=[e['event_id'] for e in events],received_rows=len(rows),feed_consumed_ml=lab.consumed_ml,privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
