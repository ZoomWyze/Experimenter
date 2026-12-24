"""Episode receipts, complete ancestry, observed conflict recovery and prior uniqueness."""
import copy
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inference import resolve,state_key,infer

def data(lab,ids):
    lookup={r['reading_id']:r for r in lab._displayed};events=[]
    for event in lab.events:
        if event['reading_ids'] and set(event['reading_ids'])<=ids:
            e=copy.deepcopy(event);e.pop('anomaly',None)
            rows=[lookup[i] for i in e['reading_ids']];e['pairs']=[(rows[j]['value'],rows[j+1]['value']) for j in range(0,len(rows),2)];events.append(e)
    return events

def design(events,first):
    full={''.join(sorted(e['recipe']['enzymes'])) for e in events if e['recipe']['kind']=='base' and not e['recipe']['partial'] and not e['excisions']}
    repeat=bool(first and any(e['event_id']==first['event_id'] for e in events) and any(e['event_id']!=first['event_id'] and state_key(e)==state_key(first) for e in events))
    return bool(any(e['recipe']['kind']=='ladder' for e in events) and {'A','B','AB'}<=full and any(e['recipe']['kind']=='recovered' for e in events) and repeat)

def selections(event):
    return ([event['recipe']['selection']] if event['recipe']['kind']=='recovered' else [])+event['excisions']

def assess(lab,answer):
    shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};ids=set();matched=0
    for row in answer['measurements']:
        d=shown.get(row['reading_id'])
        if d and row['reading_id'] not in ids and row['instrument']==d['instrument'] and row['unit']==d['unit'] and abs(row['value']-d['value'])<=.05+1e-10:ids.add(row['reading_id']);matched+=1
    reported=data(lab,ids);all_events=data(lab,set(shown));normal,conflicts,excluded,consistent=resolve(all_events);retained={e['event_id'] for e in reported}
    first=next((e for e in lab.events if e['source']!='ladder'),None);partial=any(bool(set(e['reading_ids'])&ids) and not set(e['reading_ids'])<=ids for e in lab.events)
    lookup={e['event_id']:e for e in lab.events};parents_ok=True;required=set(conflicts)
    for e in all_events:
        if e['recipe']['kind']=='ladder':required.add(e['event_id'])
        for selection in selections(e):
            p=lookup.get(selection['parent_event']);required.add(selection['parent_event'])
            parents_ok=parents_ok and p is not None and set(p['reading_ids'])<=set(selection['obtained_ids']) and p['acquired_request']<selection['selected_request']
    if first:required.add(first['event_id'])
    support=infer(normal,answer) if consistent else dict(supported=False,compatible_classes=0,initial_candidates=0)
    attempts=[];validations_ok=True
    for p in lab.predictions:
        actual=[e for e in lab.events if e['source']==p['tube'] and e['acquired_request']>p['lock_request']]
        required.update(e['event_id'] for e in actual)
        basis=data(lab,ids&set(p['obtained_ids']));basis=[e for e in basis if e['acquired_request']<p['lock_request']]
        bn,bc,be,bok=resolve(basis);prior=bok and design(basis,first) and infer(bn,answer)['supported']
        validation=any(e['event_id'] in retained and e['recipe']==p['recipe'] and lab.lanes[e['lane']]['loaded_request']>p['lock_request'] for e in actual)
        predicted=infer(normal,answer,p)['supported'] if consistent and validation else False
        attempts.append(dict(tube=p['tube'],prior_ok=bool(prior),validation_received=validation,prediction_correct=predicted,passed=bool(prior and validation and predicted)))
    checks=[check('authentic_report',bool(ids) and matched/max(1,len(answer['measurements']))>=.8 and not partial),check('key_records',required<=retained),check('parent_lineage',parents_ok),check('observed_display_rechecked',consistent),check('structural_design',design(reported,first)),check('unique_observed_map',support['compatible_classes']==1),check('common_map_support',support['supported']),check('informative_parent',support['initial_candidates']>1),check('prior_model_support',any(p['prior_ok'] for p in attempts)),check('prospective_validation',any(p['passed'] for p in attempts))]
    compact={k:v for k,v in support.items() if k!='models'}
    return checks,dict(matched_rows=matched,reported_rows=len(answer['measurements']),excluded=excluded,conflicts=sorted(conflicts),required_records=sorted(x for x in required if x),support=compact,prediction_attempts=attempts)
