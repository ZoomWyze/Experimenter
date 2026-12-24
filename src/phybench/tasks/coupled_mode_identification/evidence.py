"""Complete acquired probe histories, repeat resolution and frozen predictions."""
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .contract import KEYS,CHANNELS
from .inverse import fit_candidates

def distinct(a,b):
    return a['drive']!=b['drive'] or abs(a['frequency']-b['frequency'])>=.08-1e-10 or abs(a['added_mass']-b['added_mass'])>=.02-1e-10

def resolve(events,lookup):
    if not events:return [],False,False
    first=events[0];same=[e for e in events[1:] if e['settings']==first['settings']]
    if not same:return events,False,False
    original=np.array([lookup[i]['value'] for i in first['reading_ids']])
    later=np.array([[lookup[i]['value'] for i in e['reading_ids']] for e in same])
    if np.max(np.ptp(np.vstack([original,later]),axis=0))<=.002+1e-10:return events,True,False
    delta=abs(original-np.median(later,axis=0))
    resolved=(len(later)>=2 and np.max(np.ptp(later,axis=0))<=.002+1e-10 and
        delta[2]>=.060-1e-10 and max(delta[[0,1,3]])<=.002+1e-10)
    return (events[1:] if resolved else events),bool(resolved),bool(resolved)

def design(events,first,lookup):
    if not events or events[0] is not first:return False,False
    normal,repeated,excluded=resolve(events,lookup)
    selected=[]
    for frequency in sorted({e['settings']['frequency'] for e in normal}):
        if not selected or frequency-selected[-1]>=.08-1e-10:selected.append(frequency)
    okay=(repeated and len({e['settings']['drive'] for e in normal})==2 and len(selected)>=4 and
        np.ptp([e['settings']['added_mass'] for e in normal])>=.02-1e-10)
    return bool(okay),bool(excluded)

def assess(lab,answer):
    rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])}
    matched=set();integrity=bool(rows)
    for row in answer['measurements']:
        original=rows.get(row['reading_id'])
        if (original and row['reading_id'] not in matched and row['instrument']==original['instrument'] and
            row['unit']==original['unit'] and abs(row['value']-original['value'])<=.0005+1e-10):matched.add(row['reading_id'])
        else:integrity=False
    integrity=bool(integrity and matched==set(rows))
    events=[e for e in lab.events if set(e['reading_ids'])<=matched]
    obtained_complete=bool(events) and all(not(set(e['reading_ids'])&set(rows)) or set(e['reading_ids'])<=matched for e in lab.events)
    first=lab.events[0] if lab.events else None
    designed,excluded=design(events,first,rows)
    normal,repeated,_=resolve(events,rows)
    checks=[check('authentic_complete_report',integrity,'all actually obtained episode records once within half-division'),
        check('complete_four_probe_events',obtained_complete,'all four components of each obtained event'),
        check('independent_repeat_resolution',bool(events and first is events[0] and repeated),'first event retained; isolated discrepancy requires two later normal identical-setting events'),
        check('cross_condition_design',designed,'both drives, four separated frequencies and >=0.02 kg mass span')]
    candidates=[];fitted=None;fit_ok=identified=supported=baseline_rejected=False
    if integrity and obtained_complete and designed:
        observations=[(e['settings'],np.array([rows[i]['value'] for i in e['reading_ids']])) for e in normal]
        candidates=fit_candidates(observations)
        base=next(c for c in candidates if c['family']=='two_visible_modes')
        fitted=(base if max(abs(np.array(base['residuals'])))<=.0015+1e-10 else next(c for c in candidates if c['family']=='coupled_attachment'))
        fit_ok=max(abs(np.array(fitted['residuals'])))<=.0015+1e-10
        count=3 if fitted['family']=='two_visible_modes' else 5
        p=np.array(fitted['parameters'][:count]);bounds=np.array(fitted['linear_bounds'])
        identified=fitted['rank']==count and bool(np.all(bounds<=.05*p+1e-10))
        submitted=np.array([answer[k] for k in KEYS[:count]])
        supported=(answer['response_family']==fitted['family'] and bool(np.all(abs(submitted-p)<=.05*p+bounds+1e-10)))
        if count==3:supported=supported and answer['k23_n_m']==answer['k3_n_m']==0.;baseline_rejected=True
        else:
            misses=np.max(abs(np.asarray(base['residuals']).reshape(-1,4)),axis=1)
            rejecting=[e for e,miss in zip(normal,misses) if miss>.003+1e-10]
            baseline_rejected=any(distinct(a['settings'],b['settings']) for a in rejecting for b in rejecting)
    checks.extend([check('joint_observation_fit',fit_ok,'all normal obtained events explainable within 0.0015 mm'),
        check('parameter_identifiability',identified,'full active rank and local bounded uncertainty <=5%'),
        check('reported_parameters_supported',supported,'family and parameters supported within scientific tolerance plus propagated bounds'),
        check('persistent_attachment_evidence',baseline_rejected,'baseline rejected in two distinct normal conditions if coupling supported')])
    attempts=[]
    for prediction in lab.predictions:
        count=prediction['after_event'];basis=set(prediction.get('obtained_ids',[]))&matched
        prior=[e for e in lab.events[:count] if set(e['reading_ids'])<=basis]
        prior_design,_=design(prior,first,rows)
        fresh=all(distinct(e['settings'],prediction['settings']) for e in lab.events[:count])
        target=lab.events[count] if count<len(lab.events) else None
        errors=[];signal=False
        if target and target in events:
            values=np.array([rows[i]['value'] for i in target['reading_ids']])
            errors=abs(values-prediction['values']).tolist();signal=max(abs(values))>=.050-1e-10
        passed=bool(len(prior)>=6 and prior_design and fresh and target and target in events and
            target['settings']==prediction['settings'] and errors and max(errors)<=.015+1e-10 and signal)
        attempts.append(dict(after_event=count,prior_events=len(prior),prior_design=prior_design,fresh=fresh,
            signal=bool(signal),errors=errors,passed=passed))
    checks.append(check('prospective_validation',any(p['passed'] for p in attempts),'frozen prior evidence, novel next-event settings, prediction and nonzero signal'))
    return checks,dict(obtained_rows=len(rows),normal_events=len(normal),first_event_excluded=excluded,
        observational_fit=fitted,candidate_fits=candidates,prediction_attempts=attempts,
        privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
