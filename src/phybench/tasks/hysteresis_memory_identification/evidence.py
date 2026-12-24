"""Received paired cursor samples, magnetic history and prospective support."""
import math
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .model import MU0
from .support import assess_points,bounds

def history_design(history, events):
    """Evaluate the same design on a whole episode or a matched precommit prefix."""
    samples=[e for e in events if e['kind']=='sample']
    minor=set();previous=None
    for e in (event for event in history if event['kind']=='sample' and event['start']!=event['target']):
        if (e in samples and previous is not None and math.isclose(previous['target'],e['start'],rel_tol=0,abs_tol=1e-6)
                and (previous['target']-previous['start'])*(e['target']-e['start'])<0
                and 0<abs(e['start'])<1400 and e['start']*e['target']<0):
            minor.add(round(e['start'],3))
        previous=e
    first=next((e for e in history if e['kind']=='sample' and e['start']!=e['target']),None)
    repeat=False
    if first and first in samples:
        for e in samples:
            if e is first or any(e[k]!=first[k] for k in ('start','target','duration')):continue
            hist=e['history']
            if len(hist)>=2 and hist[-1][0]==-1800 and hist[-1][1]>=20 and hist[-2][0]==-1800:repeat=True
    return {'reference':any(e['kind']=='reference' for e in events),
            'saturated':any(e['target']==1800 for e in samples) and any(e['target']==-1800 for e in samples),
            'minor_reversals':len(minor),
            'ramp_durations':len({e['duration'] for e in samples if e['start']!=e['target']}),
            'dwell':any(e['start']==e['target'] for e in samples),
            'independent_replay':repeat,'replay_target':first['event_id'] if first else None}


def supported_design(details):
    return (details['reference'] and details['saturated'] and details['minor_reversals']>=3 and
            details['ramp_durations']>=2 and details['dwell'] and details['independent_replay'])


def paired(e,ids):
    return [i for i in range(e['points']) if set(e['reading_ids'][2*i:2*i+2])<=ids]


def complete(e,ids):
    points=paired(e,ids)
    return 0 in points and e['points']-1 in points and any(0<i<e['points']-1 for i in points)


def independent_replays(first,events):
    result=[]
    if first:
        for e in events:
            hist=e['history']
            if (e is not first and e['kind']=='sample' and all(e[k]==first[k] for k in ('start','target','duration','points'))
                and len(hist)>=2 and hist[-1][0]==-1800 and hist[-1][1]>=20 and hist[-2][0]==-1800):result.append(e)
    return result


def resolve(first,events,rows,ids):
    replays=independent_replays(first,events)
    if first is None:return [],False,[]
    midpoint=first['points']//2
    candidates=[e for e in replays if midpoint in paired(e,ids)]
    if midpoint not in paired(first,ids):return [],True,[]
    original=rows[first['reading_ids'][2*midpoint+1]]['value']
    conflicts=[e for e in candidates if abs(rows[e['reading_ids'][2*midpoint+1]]['value']-original)>.0001+1e-12]
    if not conflicts:return [],True,[]
    common=set(paired(first,ids))
    for e in conflicts:common &= set(paired(e,ids))
    good=len(conflicts)>=2 and len(common)>=3
    for i in common:
        values=[rows[e['reading_ids'][2*i+1]]['value'] for e in conflicts]
        good=good and max(values)-min(values)<=.0001+1e-12
        old=rows[first['reading_ids'][2*i+1]]['value']
        good=good and all(abs(v-old)>.002+1e-12 if i==midpoint else abs(v-old)<=.0001+1e-12 for v in values)
    return ([first['reading_ids'][2*midpoint+1]] if good else []),bool(good),[e['event_id'] for e in conflicts]


def relaxation(events,rows,ids):
    changing=set();excitation=None
    for e in events:
        if e['kind']!='sample':continue
        if e['start']!=e['target']:excitation=e['event_id'];continue
        ps=paired(e,ids)
        if 0 in ps and e['points']-1 in ps:
            first,last=e['reading_ids'][1],e['reading_ids'][-1]
            if abs(rows[first]['value']-rows[last]['value'])>.002+1e-12:changing.add(excitation)
    changing.discard(None)
    return sorted(changing)


def assess(lab,answer):
    rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])}
    matched=set()
    for r in answer['measurements']:
        old=rows.get(r['reading_id']);tolerance=.5 if r['instrument']=='field' else .00005
        if old and r['reading_id'] not in matched and r['instrument']==old['instrument'] and r['unit']==old['unit'] and abs(r['value']-old['value'])<=tolerance+1e-12:matched.add(r['reading_id'])
    integrity=bool(answer['measurements'] and len(matched)/len(answer['measurements'])>=.8)
    events=[e for e in lab.events if complete(e,matched)]
    retained=[e for e in lab.events if set(e['reading_ids'])&matched]
    pair_integrity=all(not(set(e['reading_ids'][2*i:2*i+2])&matched) or set(e['reading_ids'][2*i:2*i+2])<=matched for e in lab.events for i in range(e['points']))
    first=next((e for e in lab.events if e['kind']=='sample' and e['start']!=e['target']),None)
    first_kept=bool(first and first in events and first['points']//2 in paired(first,matched))
    designed=history_design(lab.events,events)
    excluded,resolved,conflicts=resolve(first,events,rows,matched)
    obtained={r for r in rows};_,_,all_conflicts=resolve(first,lab.events,rows,obtained)
    kept=not set(all_conflicts)-{e['event_id'] for e in events}
    model=assess_points(lab.events,rows,matched,answer,excluded)
    reference=bool(any(e['kind']=='reference' for e in events))
    for e in events:
        if e['kind']=='reference':
            for i in paired(e,matched):
                h,b=e['reading_ids'][2*i:2*i+2]
                reference=reference and abs(rows[b]['value']-MU0*rows[h]['value'])<=.00005+MU0*.5+1e-12
    relaxed=relaxation(events,rows,matched)
    persistent=answer['response_family']!='relaxing' or len(relaxed)>=2
    attempts=[];validations=True
    envelopes=bounds(lab.events,answer)
    for p in lab.predictions:
        index=p['after_event'];prior=lab.events[:index];ids=matched&set(p['obtained_ids'])
        used=[e for e in prior if complete(e,ids)];details=history_design(prior,used)
        ex,res,_=resolve(first,used,rows,ids)
        support=assess_points(prior,rows,ids,answer,ex)
        prior_reference=any(e['kind']=='reference' for e in used)
        prior_relaxation=answer['response_family']!='relaxing' or len(relaxation(used,rows,ids))>=2
        prior_ok=bool(supported_design(details) and res and support['passed'] and prior_reference and prior_relaxation
            and first and first in used and first['points']//2 in paired(first,ids))
        target=lab.events[index] if index<len(lab.events) else None
        if target:validations=bool(validations and target in events)
        same=bool(target and target in events and target['kind']=='sample' and target['target']==p['target'] and target['duration']==p['duration']
            and target['history']==p['history'] and target['acquired_request']>p['lock_request'])
        error=None;predicted_support=False
        if same:
            error=abs(rows[target['reading_ids'][-1]]['value']-p['value'])
            low,high=envelopes[index];predicted_support=bool(low[-1]-.002<=p['value']<=high[-1]+.002)
        attempts.append(dict(after_event=index,prior_design=details,prior_model_support=support,prior_ok=prior_ok,same=same,
            prediction_error_t=error,prediction_supported=predicted_support,passed=bool(prior_ok and same and predicted_support and error<=.002+1e-12)))
    checks=[check('authentic_report',integrity),check('paired_points',pair_integrity),
        check('key_records',bool(retained and all(complete(e,matched) for e in retained) and first_kept)),
        check('history_design',bool(supported_design(designed))),check('reference_channel',bool(reference)),
        check('observed_conflicts_retained',kept),check('repeat_history',resolved),check('reported_model_supported',model['passed']),
        check('persistent_relaxation',persistent),check('validation_records_retained',validations),
        check('prospective_path',any(a['passed'] for a in attempts))]
    return checks,dict(history_design=designed,matched_events=[e['event_id'] for e in events],received_rows=len(rows),
        excluded_midpoint_ids=excluded,conflicting_replays=conflicts,model_support=model,relaxation_excitations=relaxed,
        prediction_attempts=attempts,privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
