"""Joint voltage support and prospective checks using received displays only."""
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inference import fit_rows,parameter_allowance,response,propagated,KEYS

INSTRUMENTS=('field_t','current_ma','longitudinal_mv','transverse_mv')


def values(e, rows):
    v={rows[i]['instrument']:rows[i]['value'] for i in e['reading_ids']}
    return tuple(v[k] for k in INSTRUMENTS)


def condition(e):return (e['field'],e['current'])


def resolve(events,rows):
    excluded=[];resolved=True
    for c in {condition(e) for e in events}:
        group=[e for e in events if condition(e)==c]
        v=[np.asarray(values(e,rows)[2:]) for e in group]
        if all(max(abs(a-b))<=.001+1e-12 for a in v for b in v):continue
        candidates=[]
        for j,e in enumerate(group):
            rest=[k for k in range(len(group)) if k!=j]
            if (sum(k>j for k in rest)>=2 and
                all(max(abs(v[a]-v[b]))<=.001+1e-12 for a in rest for b in rest) and
                all(max(abs(v[j]-v[k]))>.01+1e-12 for k in rest)):
                candidates.append(e['event_id'])
        if len(candidates)==1:excluded.extend(candidates)
        else:resolved=False
    return excluded,bool(resolved and len(excluded)<=1)


def design(events,first):
    fields=sorted({round(abs(e['field']),6) for e in events})
    polarity=any(b>0 and all(any(abs(e['field']-sb*b)<1e-9 and abs(e['current']-si*i)<1e-9 for e in events)
                 for sb in (-1,1) for si in (-1,1)) for b in fields for i in {abs(e['current']) for e in events})
    repeat=bool(first and any(e['event_id']!=first['event_id'] and condition(e)==condition(first) for e in events))
    spanning=bool(len(fields)>=6 and fields[0]<=.15+1e-12 and fields[-1]>=1.8-1e-12 and polarity)
    return dict(spanning=spanning,polarity=polarity,repeat=repeat,absolute_fields=fields,passed=spanning and repeat)


def support(events,rows,excluded):
    normal=[e for e in events if e['event_id'] not in excluded]
    fitted=fit_rows(tuple(values(e,rows) for e in normal));est=fitted['selected']
    p=np.asarray(est['parameters']); bounds=np.asarray(est['linear_bounds'])
    identifiable=bool(est['rank']==est['parameter_count'] and np.all(bounds<=parameter_allowance(p)+1e-12))
    subsets=[];persistent=True
    if est['family']=='three_channel':
        fields=sorted({abs(e['field']) for e in normal})
        for group in (set(fields[::2]),set(fields[1::2])):
            subset=[e for e in normal if abs(e['field']) in group]
            f=fit_rows(tuple(values(e,rows) for e in subset),('two_electron',)) if len(group)>=3 else None
            subsets.append(dict(fields=sorted(group),fit=f))
        persistent=all(s['fit'] and not s['fit']['selected']['feasible'] for s in subsets)
    unique=len(fitted['feasible_families'])==1
    return dict(fit=fitted,identifiable=identifiable,unique=unique,persistent=bool(persistent),subset_fits=subsets,
                passed=bool(est['feasible'] and identifiable and unique and persistent))


def parameters_supported(answer,fitted):
    est=fitted['fit']['selected'];p=np.asarray(est['parameters'])
    candidate=np.array([answer[k] for k in KEYS[:len(p)]])
    return bool(answer['carrier_family']==est['family'] and np.all(abs(candidate-p)<=parameter_allowance(p)+np.asarray(est['linear_bounds'])+1e-12))


def assess(lab,answer):
    rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])}
    matched=set();supplied=answer['measurements']
    for r in supplied:
        if not isinstance(r,dict) or not isinstance(r.get('reading_id'),str):continue
        old=rows.get(r['reading_id']);value=r.get('value')
        if (old and r['reading_id'] not in matched and r.get('instrument')==old['instrument'] and r.get('unit')==old['unit']
            and type(value) in (int,float) and np.isfinite(value) and abs(value-old['value'])<=.0005+1e-12):matched.add(r['reading_id'])
    integrity=bool(supplied and len(matched)/len(supplied)>=.8)
    events=[e for e in lab.events if set(e['reading_ids'])<=matched]
    complete=all(not(set(e['reading_ids'])&matched) or set(e['reading_ids'])<=matched for e in lab.events)
    obtained=[e for e in lab.events if set(e['reading_ids'])<=set(rows)]
    first=lab.events[0] if lab.events else None
    first_kept=bool(first and first in events)
    conflicts=set()
    for a in obtained:
        for b in obtained:
            if condition(a)==condition(b) and max(abs(np.asarray(values(a,rows)[2:])-np.asarray(values(b,rows)[2:])))>.001+1e-12:
                conflicts.update((a['event_id'],b['event_id']))
    retained=conflicts<={e['event_id'] for e in events}
    excluded,resolved=resolve(events,rows)
    normal=[e for e in events if e['event_id'] not in excluded]
    designed=design(normal,first)
    fitted=support(events,rows,excluded) if designed['passed'] and resolved and complete and integrity else None
    attempts=[];validations_retained=True
    for pred in lab.predictions:
        count=pred['after_event'];basis=set(pred['obtained_ids'])&matched
        prior=[e for e in lab.events[:count] if set(e['reading_ids'])<=basis]
        ex,res=resolve(prior,rows)
        des=design([e for e in prior if e['event_id'] not in ex],first)
        pf=support(prior,rows,ex) if des['passed'] and res and first in prior else None
        target=lab.events[count] if count<len(lab.events) else None
        if target and set(target['reading_ids'])&set(rows):validations_retained=bool(validations_retained and target in events)
        fresh=all(abs(e['field']-pred['field'])>=.05-1e-12 for e in lab.events[:count])
        same=bool(target and target in events and condition(target)==condition(pred) and target['acquired_request']>pred['lock_request'])
        error=None;basis_error=None;spread=None;basis_ok=False
        predicted=np.array([pred[k] for k in INSTRUMENTS[2:]])
        if same:
            observed=np.array(values(target,rows)[2:]);error=abs(predicted-observed)
            tolerance=np.maximum(.03,.01*abs(observed))
        if pf and pf['passed']:
            est=pf['fit']['selected'];calculated=response([[pred['field'],pred['current']]],est['parameters'],est['family'])
            basis_error=abs(predicted-calculated);spread=np.asarray(propagated(pred['field'],pred['current'],est))
            basis_ok=bool(parameters_supported(answer,pf) and np.all(basis_error<=np.maximum(.03,.01*abs(calculated))+spread+1e-12))
        passed=bool(pf and pf['passed'] and fresh and same and basis_ok and np.all(error<=tolerance+1e-12))
        attempts.append(dict(after_event=count,prior_design=des,prior_resolved=res,prior_fit=pf,fresh=fresh,same=same,
            error_mv=error.tolist() if error is not None else None,basis_error_mv=basis_error.tolist() if basis_error is not None else None,
            propagation_mv=spread.tolist() if spread is not None else None,passed=passed))
    checks=[check('authentic_report',integrity,'at least 80 percent distinct received half-division matches'),
        check('complete_used_events',complete,'all four matched instrument rows per used event'),check('first_acquisition_retained',first_kept),
        check('spanning_design',designed['spanning']),check('independent_repeat',designed['repeat']),
        check('observed_conflicts_retained',retained),check('local_conflict_resolution',resolved),
        check('joint_tensor_fit',bool(fitted and fitted['fit']['selected']['feasible'])),
        check('identifiable_family',bool(fitted and fitted['unique'] and fitted['identifiable'])),
        check('persistent_structure',bool(fitted and fitted['persistent'])),
        check('reported_parameters_supported',bool(fitted and parameters_supported(answer,fitted))),
        check('validation_records_retained',validations_retained),check('prospective_validation',any(a['passed'] for a in attempts))]
    return checks,dict(received_rows=len(rows),matched_events=[e['event_id'] for e in events],excluded_conflicts=excluded,
        design=designed,observational_fit=fitted,prediction_attempts=attempts,privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
