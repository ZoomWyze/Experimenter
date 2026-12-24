"""Complete selected/delivered profiles with observed anomaly controls and frozen prior support."""
import copy
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inference import resolve,witness,baseline_exclusion

def data(lab,ids):
 lookup={r['reading_id']:r for r in lab._displayed};out=[]
 for event in lab.events:
  if set(event['reading_ids'])<=ids:
   e={k:copy.deepcopy(v) for k,v in event.items() if k!='anomaly'};rows=[lookup[i] for i in e['reading_ids']];e['power_W']=rows[0]['value'];e['temperatures']=[r['value'] for r in rows[1:]];out.append(e)
 return out

def spanning(events,count):
 powers={e['power_W'] for e in events};return len(powers)>=count and max(powers)-min(powers)>=5-1e-9

def assess(lab,answer):
 shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};ids=set();matches=0
 for r in answer['measurements']:
  d=shown.get(r['reading_id'])
  if d and r['reading_id'] not in ids and r['instrument']==d['instrument'] and r['unit']==d['unit'] and abs(r['value']-d['value'])<=.05+1e-10:ids.add(r['reading_id']);matches+=1
 reported=data(lab,ids);all_events=data(lab,set(shown));normal,conflicts,excluded,ok=resolve(all_events);retained={e['event_id'] for e in reported};required=set(conflicts);attempts=[];kind=answer['model_class']
 partial=any(bool(set(e['reading_ids'])&ids) and not set(e['reading_ids'])<=ids for e in lab.events)
 current=witness(normal,kind,answer) if ok else None;excludes,powers=baseline_exclusion(normal,kind)
 for p in lab.predictions:
  actual=[e for e in lab.events[p['after_event']:] if e['power_W']==p['power_W']];required.update(e['event_id'] for e in actual)
  basis=data(lab,ids&set(p['obtained_ids']));basis=[e for e in basis if e['acquired_request']<p['lock_request']];bn,bc,be,bok=resolve(basis)
  prior=bool(bok and spanning(bn,2) and witness(bn,kind,answer) and baseline_exclusion(bn,kind)[0])
  actual_ids={e['event_id'] for e in actual};matched=[e for e in normal if e['event_id'] in retained&actual_ids and e['acquired_request']>p['lock_request']]
  correct=any(all(abs(a-b)<=.4+1e-10 for a,b in zip(e['temperatures'],p['temperatures_C'])) for e in matched)
  attempts.append(dict(power_W=p['power_W'],prior_ok=prior,prediction_correct=correct,passed=prior and correct))
 checks=[check('authentic_report',bool(ids) and matches/max(1,len(answer['measurements']))>=.8 and not partial),check('key_records',required<=retained),check('independent_repeat',ok and conflicts<=retained),check('complete_design',spanning(reported,3)),check('common_conduction_model',current is not None),check('persistent_structure',excludes),check('prior_model_support',any(p['prior_ok'] for p in attempts)),check('prospective_validation',any(p['passed'] for p in attempts))]
 return checks,dict(matched_rows=matches,reported_rows=len(answer['measurements']),excluded=excluded,conflicts=sorted(conflicts),support=current,baseline_excluded_powers=powers,prediction_attempts=attempts,complete_events=sorted(retained))
