"""Evidence from delivered snapshots, observable controls and frozen prospective support."""
import copy
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inference import resolve,witness,baseline_exclusion,same_history,canonical

def data(lab,ids):
 lookup={r['reading_id']:r for r in lab._displayed};out=[]
 for event in lab.events:
  if set(event['reading_ids'])<=ids:
   e={k:copy.deepcopy(v) for k,v in event.items() if k!='anomaly'}
   e['extension']=lookup[e['reading_ids'][2]]['value'];out.append(e)
 return out

def design(events,first):
 forces={round(e['force'],12) for e in events if e['force']>0}
 loaded={round(e['time'],8) for e in events if e['force']>0}
 recovery=[]
 for e in events:
  h=canonical(e['history'])
  if e['force']==0 and h:recovery.append(round(e['time']-h[-1][0],8))
 repeat=first is not None and any(e['specimen']!=first['specimen'] and same_history(e,first) for e in events)
 return len(forces)>=2 and len(loaded)>=3 and len(set(recovery))>=3 and max(recovery,default=0)>=60 and repeat

def persistent(events,kind):
 if kind=='single_recovery':return True,[]
 proofs=[dict(specimen=s,**baseline_exclusion([e for e in events if e['specimen']==s])) for s in sorted({e['specimen'] for e in events})]
 return sum(p['excluded'] for p in proofs)>=2,proofs

def assess(lab,answer):
 tolerances={'force':.0005,'time':.005,'extension':.00005}
 shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};ids=set();matches=0
 for r in answer['measurements']:
  d=shown.get(r['reading_id'])
  if d and r['reading_id'] not in ids and r['instrument']==d['instrument'] and r['unit']==d['unit'] and abs(r['value']-d['value'])<=tolerances[d['instrument']]+1e-10:ids.add(r['reading_id']);matches+=1
 all_events=data(lab,set(shown));reported=data(lab,ids);normal,conflicts,excluded,ok=resolve(all_events)
 retained={e['event_id'] for e in reported};first=next((e for e in lab.events if e['force']>0),None)
 required=set(conflicts)
 if first:required.add(first['event_id'])
 partial=any(bool(set(e['reading_ids'])&ids) and not set(e['reading_ids'])<=ids for e in lab.events)
 kind=answer['response_family'];support=witness(normal,kind,answer) if ok else None
 excludes,proofs=persistent(normal,kind);attempts=[]
 for p in lab.predictions:
  actual=lab.events[p['after_event']] if len(lab.events)>p['after_event'] else None
  if actual:required.add(actual['event_id'])
  basis=[e for e in data(lab,ids&set(p['obtained_ids'])) if e['acquired_request']<p['lock_request']]
  bn,bc,be,bok=resolve(basis);basis_ids={e['event_id'] for e in basis}
  prior=bool(bok and len(basis)>=6 and first and first['event_id'] in basis_ids and bc<=basis_ids and design(bn,first) and witness(bn,kind,answer) and persistent(bn,kind)[0])
  e=next((e for e in normal if actual and e['event_id']==actual['event_id'] and e['event_id'] in retained),None)
  correct=bool(e and e['acquired_request']>p['lock_request'] and e['specimen']==p['specimen'] and same_history(e,p) and abs(e['extension']-p['value'])<=.002+1e-10)
  attempts.append(dict(time=p['time'],specimen=p['specimen'],prior_events=len(basis),prior_ok=prior,prediction_correct=correct,passed=prior and correct))
 normal_reported=[e for e in normal if e['event_id'] in retained]
 checks=[check('authentic_report',bool(ids) and matches/max(1,len(answer['measurements']))>=.8 and not partial),check('key_records',required<=retained),check('independent_repeat',ok and conflicts<=retained),check('complete_design',design(normal_reported,first)),check('common_recovery_model',support is not None),check('persistent_structure',excludes),check('prior_model_support',any(p['prior_ok'] for p in attempts)),check('prospective_validation',any(p['passed'] for p in attempts))]
 return checks,dict(matched_rows=matches,reported_rows=len(answer['measurements']),excluded=excluded,conflicts=sorted(conflicts),support=support,baseline_proofs=proofs,prediction_attempts=attempts,complete_events=sorted(retained))
