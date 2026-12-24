"""Actual display receipt, closed physical histories, and prospective validation."""
import math
import numpy as np
from phybench.core.outcomes import check
from .evaluator import parameter_tolerances
from .inverse import fit_records

def values(event,rows):return np.array([rows[i]['value'] for i in event['ids']])

def records_from(events,rows,excluded=()):
    return tuple((tuple(sorted(e['condition'].items())),e['start_time']==0,
        None if e['index'] in excluded else tuple(values(e,rows))) for e in events)

def assess_evidence(lab,answer):
    acquired=lab.obtained_ids();rows={r['reading_id']:r for r in lab._displayed if r['reading_id'] in acquired}
    matched=set();integrity=True
    for report in answer['measurements']:
        identifier=report['reading_id'];shown=rows.get(identifier)
        if (shown and identifier not in matched and report['instrument']==shown['instrument']
                and report['unit']==shown['unit'] and abs(report['value']-shown['value'])<=.0005+1e-12):
            matched.add(identifier)
        else:integrity=False
    integrity=integrity and matched==acquired and bool(acquired)
    lock=lab.lock
    complete=[e for e in lab.events if set(e['ids'])<=matched]
    before=[e for e in complete if e['index']<lock['event_count'] and set(e['ids'])<=set(lock['basis_ids'])]
    closed=[e for e in before if all(p in before for p in lab.events[:e['index']]
        if p['cartridge']==e['cartridge'])]
    history_complete=len(closed)==len(before)
    fresh=[e for e in closed if e['start_time']==0]
    first=next((e for e in closed if e['index']==0),None)
    excluded=[];anomaly_control=False
    if first:
        repeats=[e for e in fresh if e['index']>first['index'] and e['cartridge']!=first['cartridge']
            and e['condition']==first['condition']]
        for i,a in enumerate(repeats):
            for b in repeats[i+1:]:
                if a['cartridge']==b['cartridge']:continue
                if np.max(abs(values(a,rows)-values(b,rows)))>.002+1e-12:continue
                difference=abs(values(first,rows)-(values(a,rows)+values(b,rows))/2)
                if sum(difference>.04)==1 and all(x<=.002+1e-12 or x>.04 for x in difference):
                    excluded=[0];anomaly_control=True
    clean=[e for e in closed if e['index'] not in excluded]
    fresh_clean=[e for e in clean if e['start_time']==0]
    repeat=any(a['cartridge']!=b['cartridge'] and a['condition']==b['condition']
        and np.max(abs(values(a,rows)-values(b,rows)))<=.002+1e-12 for a in fresh_clean for b in fresh_clean)
    pure_a={e['condition']['feed_a'] for e in fresh_clean if e['condition']['feed_b']==0 and e['condition']['feed_a']>0}
    pure_b={e['condition']['feed_b'] for e in fresh_clean if e['condition']['feed_a']==0 and e['condition']['feed_b']>0}
    pure_contrast=(len(pure_a)>=2 and len(pure_b)>=1) or (len(pure_b)>=2 and len(pure_a)>=1)
    mixes=[e for e in fresh_clean if min(e['condition']['feed_a'],e['condition']['feed_b'])>0]
    flow_contrast=any(a['condition']['flow']!=b['condition']['flow'] and
        all(a['condition'][k]==b['condition'][k] for k in ('feed_a','feed_b','duration')) for a in mixes for b in mixes)
    water=[e for e in clean if e['condition']['feed_a']==e['condition']['feed_b']==0 and e['start_time']>0]
    memory=any(any(p['index']==e['index']-1 and p['cartridge']==e['cartridge'] and
        min(p['condition']['feed_a'],p['condition']['feed_b'])>0 for p in clean) for e in water)
    fault_exposed=(lab.difficulty in ('L2', 'L4') and bool(lab.events) and lab.events[0]['ids'][4] in acquired)
    fit=None;fit_ok=support=pattern=False;identifiable=False
    design=repeat and pure_contrast and flow_contrast and memory and history_complete
    if design:
        fit=fit_records(records_from(closed,rows,excluded));p=fit['parameters'];dual=fit['mechanism']=='dual_domain'
        limits=parameter_tolerances(p);active=range(6) if dual else range(4)
        fit_ok=fit['max_residual']<=.0015+1e-12
        identifiable=fit['rank']==len(active) and all(1.96*fit['parameter_se'][j]<=limits[j] for j in active)
        support=(lock['mechanism']==fit['mechanism'] and all(abs(lock['parameters'][j]-p[j])<=
            limits[j]+2.576*fit['parameter_se'][j]+1e-9 for j in active) and (dual or lock['parameters'][4:]==[0.,0.]))
        affected={e['cartridge'] for e,error in zip(closed,fit['single_event_residuals']) if error is not None and error>.0015+1e-12}
        pattern=not dual or (len(affected)>=2 and memory)
    after=[e for e in complete if e['index']>=lock['event_count']]
    head=next((e for e in after if e['condition']==lock['condition'] and e['start_time']==0 and e['cartridge']>lock['cartridge']),None)
    tail=next((e for e in after if head and e['index']==head['index']+1 and e['cartridge']==head['cartridge']
        and e['condition']==dict(feed_a=0.,feed_b=0.,flow=head['condition']['flow'],duration=10.)),None)
    validation=bool(head and tail and sum(values(head,rows)[-2:])>=.1-1e-12)
    errors=([abs(float(value)-prediction) for e,offset in ((head,0),(tail,2))
        for value,prediction in zip(values(e,rows)[-2:],lock['predictions'][offset:offset+2])] if validation else [])
    checks=[check('authentic_complete_obtained_report',integrity),check('closed_state_histories',history_complete and bool(closed)),
        check('independent_design',bool(design)),check('exposed_anomaly_resolved',not fault_exposed or anomaly_control),
        check('observation_model_fit',fit_ok),check('parameter_identifiability',identifiable),
        check('reported_claim_supported',support),check('persistent_domain_pattern',pattern),
        check('prospective_validation',validation and all(e<=.008+1e-12 for e in errors))]
    return checks,dict(obtained_rows=len(acquired),complete_basis_events=len(before),closed_basis_events=len(closed),
        excluded_events=excluded,fit=fit,validation_errors=errors,reading_accuracy=float(integrity))
