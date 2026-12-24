"""Received event identity, display conflicts, spatial model support and recoverable validation."""
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .contract import TOLERANCES
from .inference import same,resolve,design,offset_interval,mirror_witness,support

def data(lab,ids):
    lookup={r['reading_id']:r for r in lab._displayed};out=[]
    for e in lab.events:
        if set(e['reading_ids'])<=ids:
            v={lookup[k]['instrument']:lookup[k]['value'] for k in e['reading_ids']}
            out.append(dict(event_id=e['event_id'],reading_ids=e['reading_ids'],acquired_request=e['acquired_request'],center=v['center_m'],spacing=v['spacing_m'],current=v['current_ma'],voltage=v['voltage_mv']))
    return out

def assess(lab,answer):
    shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};ids=set();matches=0
    for row in answer['measurements']:
        d=shown.get(row['reading_id'])
        if d and row['reading_id'] not in ids and row['instrument']==d['instrument'] and row['unit']==d['unit'] and abs(row['value']-d['value'])<=TOLERANCES[d['instrument']]+1e-10:ids.add(row['reading_id']);matches+=1
    complete=data(lab,ids);all_received=data(lab,set(shown));normal,conflicts,excluded,ok=resolve(all_received);retained={e['event_id'] for e in complete}
    selected=[e for e in complete if e['event_id'] not in excluded];first=next((e for e in all_received if lab.events and e['event_id']==lab.events[0]['event_id']),None)
    partial=any(bool(set(e['reading_ids'])&ids) and not set(e['reading_ids'])<=ids for e in lab.events)
    current=support(normal,answer) if ok else None
    family=answer['model_class']=='horizontal' or bool(mirror_witness(normal,answer['dip_deg']))
    attempts=[];validation_kept=True
    for p in lab.predictions:
        index=p['after_event'];actual=lab.events[index] if index<len(lab.events) else None
        if actual is not None and actual['event_id'] not in retained:validation_kept=False
        basis=data(lab,ids&set(p['obtained_ids']));basis=[e for e in basis if e['acquired_request']<p['lock_request']]
        bn,bc,be,bok=resolve(basis);prior=bok and design(basis,first) and support(bn,answer) is not None and (answer['model_class']=='horizontal' or bool(mirror_witness(bn,answer['dip_deg'])))
        calibration=offset_interval(bn);offset=(sum(calibration)/2) if calibration else None
        v=next((e for e in selected if actual and e['event_id']==actual['event_id']),None)
        accurate=bool(v and same(v,p) and offset is not None and abs(v['voltage']-p['voltage_mv'])<=.0015+.025*abs(v['voltage']-offset)+1e-10)
        attempts.append(dict(after_event=index,prior_ok=bool(prior),prediction_correct=accurate,passed=bool(prior and accurate)))
    checks=[check('authentic_report',bool(ids) and matches/max(1,len(answer['measurements']))>=.8 and not partial),
            check('first_record_and_repeat',bool(first and first['event_id'] in retained and any(e['event_id']!=first['event_id'] and same(e,first) for e in complete))),
            check('observed_conflicts_retained',conflicts<=retained),check('local_display_rechecked',ok),
            check('spanning_design',design(complete,first)),check('common_spatial_model',current is not None),
            check('persistent_structure',family),check('validation_records_retained',validation_kept),
            check('prior_model_support',any(p['prior_ok'] for p in attempts)),check('prospective_validation',any(p['passed'] for p in attempts))]
    return checks,dict(matched_rows=matches,reported_rows=len(answer['measurements']),complete_events=sorted(retained),excluded=excluded,conflicts=sorted(conflicts),support=current,mirror_witness=mirror_witness(normal,answer['dip_deg']),prediction_attempts=attempts)
