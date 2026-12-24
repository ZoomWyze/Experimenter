"""Raw event integrity, noise-aware cross-domain support and frozen predictions."""
import math
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inverse import fit,decay_rate
TOLERANCES={'decay_time_s':.005,'decay_amplitude_mm':.0005,'frequency_hz':.005,
    'drive_amplitude_mm':.0005,'response_amplitude_mm':.0005,'phase_deg':.05}

def event_value(event,rows,instrument):
    return next(rows[i]['value'] for i in event['reading_ids'] if rows[i]['instrument']==instrument)

def resolve(events,rows):
    drives=[e for e in events if e['kind']=='drive'];excluded=[];repeated=False
    keys={(e['frequency_hz'],e['drive_amplitude_mm']) for e in drives}
    for key in keys:
        group=[e for e in drives if (e['frequency_hz'],e['drive_amplitude_mm'])==key]
        if len(group)<2:continue
        amps=np.array([event_value(e,rows,'response_amplitude_mm') for e in group])
        phases=np.array([event_value(e,rows,'phase_deg') for e in group])
        if np.ptp(amps)<=.015+1e-10 and np.ptp(phases)<=.6+1e-10:repeated=True;continue
        for j,event in enumerate(group):
            others=[i for i in range(len(group)) if i!=j]
            if (sum(i>j for i in others)>=2 and np.ptp(amps[others])<=.015+1e-10 and
                np.ptp(phases[others])<=.6+1e-10 and abs(amps[j]-np.median(amps[others]))>=.100-1e-10 and
                abs(phases[j]-np.median(phases[others]))<=.6+1e-10):
                excluded.extend(i for i in event['reading_ids'] if rows[i]['instrument']=='response_amplitude_mm');repeated=True
    return excluded,bool(repeated and len(excluded)<=1)

def design(events):
    drives=[e for e in events if e['kind']=='drive']
    frequencies=[]
    all_frequencies=sorted({e['frequency_hz'] for e in drives})
    for f in all_frequencies:
        if not frequencies or f-frequencies[-1]>=.20-1e-10:frequencies.append(f)
    return bool(any(e['kind']=='decay' for e in events) and len(frequencies)>=4 and
        all_frequencies[-1]-all_frequencies[0]>=1.-1e-10 and
        np.ptp([e['drive_amplitude_mm'] for e in drives])>=.05-1e-10)

def points(events,rows,excluded=()):
    result=[]
    for e in events:
        if e['kind']=='decay':
            times=[rows[i]['value'] for i in e['reading_ids'] if rows[i]['instrument']=='decay_time_s']
            amplitudes=[rows[i] for i in e['reading_ids'] if rows[i]['instrument']=='decay_amplitude_mm']
            result.extend(dict(kind='decay',x=t,value=r['value'],event_id=e['event_id']) for t,r in zip(times,amplitudes))
        else:
            for i in e['reading_ids']:
                r=rows[i]
                if i not in excluded and r['instrument'] in ('response_amplitude_mm','phase_deg'):
                    result.append(dict(kind='amplitude' if r['instrument']=='response_amplitude_mm' else 'phase',
                        x=e['frequency_hz'],drive=e['drive_amplitude_mm'],value=r['value'],event_id=e['event_id']))
    return result

def assess(lab,answer):
    rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])}
    matched=set();integrity=bool(rows)
    for r in answer['measurements']:
        original=rows.get(r['reading_id'])
        if (original and r['reading_id'] not in matched and r['instrument']==original['instrument'] and
            r['unit']==original['unit'] and abs(r['value']-original['value'])<=TOLERANCES[r['instrument']]+1e-10):matched.add(r['reading_id'])
        else:integrity=False
    integrity=bool(integrity and matched==set(rows))
    events=[e for e in lab.events if set(e['reading_ids'])<=matched]
    complete=bool(events) and all(not(set(e['reading_ids'])&set(rows)) or set(e['reading_ids'])<=matched for e in lab.events)
    excluded,repeated=resolve(events,rows);designed=design(events)
    estimate=None;driven=None;decay=None;baseline=None;fit_ok=identifiable=supported=persistent=False
    if integrity and complete and repeated and designed:
        data=points(events,rows,excluded);estimate=fit(data);p=np.array(estimate['parameters']);bounds=np.array(estimate['linear_bounds'])
        fit_ok=estimate['max_normalized_residual']<=1+1e-10
        identifiable=estimate['rank']==2 and bool(np.all(bounds<=np.array([.06,.15])*p+1e-10))
        submitted=np.array([answer['natural_frequency_hz'],answer['damping_ratio']])
        supported=(bool(np.all(abs(submitted-p)<=np.array([.06,.15])*p+bounds+1e-10)) and
            answer['model_family']==('high' if p[1]>.18 else 'baseline'))
        if p[1]>.18:
            drive_data=[q for q in data if q['kind']!='decay'];decay_data=[q for q in data if q['kind']=='decay']
            driven=fit(drive_data);decay=decay_rate(decay_data);baseline=fit(drive_data,.18)
            f,z=driven['parameters'];bf,bz=driven['linear_bounds']
            misses={q['x'] for q,r in zip(drive_data,baseline['normalized_residuals']) if abs(r)>1+1e-10}
            persistent=(z-bz>.18 and (decay['rate']-decay['bound'])/(2*math.pi*(f+bf))>.18 and
                any(abs(a-b)>=.20-1e-10 for a in misses for b in misses))
        else:persistent=True
    attempts=[]
    for prediction in lab.predictions:
        count=prediction['after_event'];basis=set(prediction['obtained_ids'])&matched
        prior=[e for e in lab.events[:count] if set(e['reading_ids'])<=basis]
        _,prior_repeat=resolve(prior,rows)
        fresh=all(abs(e['frequency_hz']-prediction['frequency_hz'])>=.10-1e-10 for e in lab.events[:count] if e['kind']=='drive')
        target=lab.events[count] if count<len(lab.events) else None
        error=None;signal=False;same=False
        if target and target in events and target['kind']=='drive':
            same=(target['frequency_hz']==prediction['frequency_hz'] and target['drive_amplitude_mm']==prediction['drive_amplitude_mm'])
            actual=event_value(target,rows,'response_amplitude_mm');error=abs(actual-prediction['amplitude_mm']);signal=actual>=.060-1e-10
        passed=bool(design(prior) and prior_repeat and fresh and same and signal and error is not None and error<=.020+1e-10)
        attempts.append(dict(after_event=count,prior_design=design(prior),prior_repeat=prior_repeat,fresh=fresh,
            same=bool(same),signal=bool(signal),error=error,passed=passed))
    checks=[check('authentic_complete_report',integrity,'every obtained episode ID once within half-division'),
        check('complete_instrument_events',complete,'all 18 decay or 4 driven records obtained together'),
        check('independent_repeat_resolution',repeated,'normal independent control or isolated amplitude with two later normal controls'),
        check('cross_domain_design',designed,'complete decay, separated frequency/drive spans'),
        check('joint_observation_fit',fit_ok,'noise-aware shared envelope, amplitude and phase residuals'),
        check('parameter_identifiability',identifiable,'full rank and local sensitivity bounds <= scientific tolerance'),
        check('reported_parameters_supported',supported,'classification and parameters supported with rounding allowance'),
        check('persistent_high_damping',persistent,'independent decay and drive support high damping and reject baseline at two frequencies'),
        check('prospective_validation',any(p['passed'] for p in attempts),'frozen obtained basis, exact next fresh target and sufficient signal')]
    return checks,dict(excluded_amplitude_ids=excluded,obtained_rows=len(rows),complete_events=len(events),
        observational_fit=estimate,driven_fit=driven,decay_rate_fit=decay,baseline_fit=baseline,
        prediction_attempts=attempts,privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
