"""Acquired-event integrity, complex-response support and frozen fresh-condition tests."""
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inverse import fit,propagated,response,LIMITS,ALLOWANCE
TOLERANCES={'frequency_hz':.00005,'z_real':.05,'z_imag':.05}

def values(event,rows):return {rows[i]['instrument']:rows[i]['value'] for i in event['reading_ids']}
def zvalue(event,rows):
    v=values(event,rows);return complex(v['z_real'],v['z_imag'])
def resolve(events,rows):
    cells=[e for e in events if e['kind']=='cell'];excluded=[];resolved=True
    for key in {(e['frequency'],e['amplitude']) for e in cells}:
        group=[e for e in cells if (e['frequency'],e['amplitude'])==key];zz=[zvalue(e,rows) for e in group]
        if all(abs(a-b)<=.3+1e-10 for a in zz for b in zz):continue
        candidates=[]
        for j,event in enumerate(group):
            others=[i for i in range(len(group)) if i!=j]
            if (sum(i>j for i in others)>=2 and all(abs(zz[a]-zz[b])<=.3+1e-10 for a in others for b in others) and
                all(abs((zz[j]-zz[k]).real)>=10.-1e-10 and abs((zz[j]-zz[k]).imag)<=.3+1e-10 for k in others)):
                candidates.append(event['event_id'])
        if len(candidates)==1:excluded.extend(candidates)
        else:resolved=False
    return excluded,bool(resolved and len(excluded)<=1)

def design(events,rows,excluded=()):
    standards=[e for e in events if e['kind']=='standard'];cells=[e for e in events if e['kind']=='cell' and e['event_id'] not in excluded]
    calibrated=bool(standards) and all(abs(zvalue(e,rows).real-100)<=.1+1e-10 and abs(zvalue(e,rows).imag)<=.1+1e-10 for e in standards)
    fs=[]
    for f in sorted({e['frequency'] for e in cells}):
        if not fs or f/fs[-1]>=1.25-1e-10:fs.append(f)
    frequency=bool(len(fs)>=8 and fs[0]<=.03+1e-10 and fs[-1]>=3000-1e-10 and sum(f<=1 for f in fs)>=3 and sum(3<=f<=100 for f in fs)>=2)
    linear=any(a['frequency']==b['frequency'] and abs(a['amplitude']-b['amplitude'])>=3.-1e-10 and
        abs(zvalue(a,rows)-zvalue(b,rows))<=.3+1e-10 for a in cells for b in cells)
    return dict(calibrated=calibrated,frequency=frequency,linear=bool(linear),passed=bool(calibrated and frequency and linear))

def points(events,rows,excluded=()):return [(e['frequency'],zvalue(e,rows)) for e in events if e['kind']=='cell' and e['event_id'] not in excluded]

def supported_fit(events,rows,excluded=()):
    data=points(events,rows,excluded);estimate=fit(data);p=np.array(estimate['parameters']);bound=np.array(estimate['linear_bounds'])
    n=5 if estimate['family']=='finite_transmissive' else 4
    feasible=bool(estimate['feasible']);unique=len(estimate['feasible_families'])==1
    identifiable=bool(estimate['rank']==n and np.all(bound[:n]<=LIMITS[:n]*p[:n]+1e-10))
    persistent=True;subset_fits=[]
    if estimate['family']=='finite_transmissive':
        lows=sorted({f for f,z in data if f<=1});groups=(set(lows[::2]),set(lows[1::2]))
        persistent=bool(all(groups) and max(min(g) for g in groups)/min(min(g) for g in groups)>=2.-1e-10)
        for g in groups:
            subset=[(f,z) for f,z in data if f>1 or f in g]
            fitted=fit(subset,('semi_infinite',));subset_fits.append(fitted)
            persistent=bool(persistent and not fitted['feasible'])
    return dict(estimate=estimate,feasible=feasible,unique=unique,identifiable=identifiable,persistent=persistent,subset_fits=subset_fits,
        passed=bool(feasible and unique and identifiable and persistent))

def assess(lab,answer):
    rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])};matched=set();integrity=bool(rows)
    for r in answer['measurements']:
        original=rows.get(r['reading_id'])
        if (original and r['reading_id'] not in matched and r['instrument']==original['instrument'] and r['unit']==original['unit'] and
            abs(r['value']-original['value'])<=TOLERANCES[r['instrument']]+1e-10):matched.add(r['reading_id'])
        else:integrity=False
    integrity=bool(integrity and matched==set(rows))
    events=[e for e in lab.events if set(e['reading_ids'])<=matched]
    complete=bool(events) and all(not(set(e['reading_ids'])&set(rows)) or set(e['reading_ids'])<=matched for e in lab.events)
    excluded,resolved=resolve(events,rows);designed=design(events,rows,excluded);fit_result=None;supported=False
    if integrity and complete and resolved and designed['passed']:
        fit_result=supported_fit(events,rows,excluded);estimate=fit_result['estimate'];p=np.array(estimate['parameters']);bound=np.array(estimate['linear_bounds'])
        submitted=np.array([answer[k] for k in ('rs','rct','capacitance_uf','sigma','tau')])
        supported=bool(answer['model_class']==estimate['family'] and np.all(abs(submitted-p)<=LIMITS*p+bound+1e-10))
    attempts=[]
    for prediction in lab.predictions:
        count=prediction['after_event'];basis=set(prediction['obtained_ids'])&matched
        prior=[e for e in lab.events[:count] if set(e['reading_ids'])<=basis]
        partial=any(set(e['reading_ids'])&basis and not set(e['reading_ids'])<=basis for e in lab.events[:count])
        prior_excluded,prior_resolved=resolve(prior,rows);prior_design=design(prior,rows,prior_excluded)
        prior_fit=supported_fit(prior,rows,prior_excluded) if prior_design['passed'] and prior_resolved and not partial else None
        f=prediction['frequency'];fresh=all(max(e['frequency'],f)/min(e['frequency'],f)>=1.25-1e-10 for e in lab.events[:count] if e['kind']=='cell')
        target=lab.events[count] if count<len(lab.events) else None;error=None;limit=None;basis_error=None;basis_ok=False
        same=bool(target and target in events and target['kind']=='cell' and target['frequency']==f and target['amplitude']==prediction['amplitude'])
        if same:
            z=zvalue(target,rows);limit=max(1.,.01*abs(z));error=[abs(z.real-prediction['z_real']),abs(z.imag-prediction['z_imag'])]
        if prior_fit and prior_fit['passed']:
            estimate=prior_fit['estimate'];z=complex(response(f,estimate['parameters']));spread=propagated(f,estimate)
            basis_error=np.array([abs(z.real-prediction['z_real']),abs(z.imag-prediction['z_imag'])]);basis_ok=bool(np.all(basis_error<=max(1.,.01*abs(z))+spread+1e-10));basis_error=basis_error.tolist()
        passed=bool(prior_fit and prior_fit['passed'] and not partial and fresh and same and basis_ok and max(error)<=limit+1e-10)
        attempts.append(dict(after_event=count,prior_design=prior_design,prior_resolved=prior_resolved,prior_fit=prior_fit,
            fresh=fresh,same=same,error=error,limit=limit,basis_error=basis_error,basis_supported=basis_ok,passed=passed))
    checks=[check('authentic_complete_report',integrity,'all obtained IDs exactly once within half-division'),
        check('complete_acquisition_triples',complete,'no partial obtained acquisition'),check('reference_calibration',designed['calibrated'],'100+0j within 0.1 ohm each'),
        check('frequency_coverage',designed['frequency'],'eight separated frequencies with low/mid/high coverage'),
        check('amplitude_linearity',designed['linear'],'independent amplitudes separated by 3 mV, complex difference <=0.3 ohm'),
        check('local_conflict_resolution',resolved,'at most one real conflict with two later same-setting controls'),
        check('joint_complex_fit',bool(fit_result and fit_result['feasible']),'each genuine component residual <=0.051 ohm'),
        check('identifiable_response_family',bool(fit_result and fit_result['unique'] and fit_result['identifiable']),'unique feasible family and local parameter bounds'),
        check('reported_parameters_supported',supported,'observation-supported family and rounding allowance'),
        check('persistent_finite_boundary',bool(fit_result and fit_result['persistent']),'two low-frequency subsets independently reject semi-infinite model'),
        check('prospective_validation',any(a['passed'] for a in attempts),'complete frozen basis, supported lock and exact next fresh cell condition')]
    return checks,dict(obtained_rows=len(rows),matched_events=len(events),excluded_conflict_events=excluded,observational_fit=fit_result,
        prediction_attempts=attempts,privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
