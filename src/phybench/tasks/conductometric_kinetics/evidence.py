"""Acquired displays, robust standard calibration and identifiable reaction histories."""
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .contract import FIELDS
from .inverse import fit_observations,fit_series

def tolerances(p):return np.array([.08*abs(p[0]),.08*abs(p[1]),.04])

def calibration(values):
    if len(values)<2:return None,False,False
    values=np.array(values)
    if np.ptp(values)<=.010+1e-10:return float(np.median(values)),True,False
    later=values[1:]
    if len(later)>=2 and np.ptp(later)<=.010+1e-10 and abs(values[0]-np.median(later))>=.200-1e-10:
        return float(np.median(later)),True,True
    return None,False,False

def assess_evidence(lab,answer):
    rows={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])}
    matched=set();integrity=bool(rows)
    tolerances_reading=dict(conductivity=.005,temperature=.05,time=.5)
    for report in answer['measurements']:
        rid=report['reading_id'];shown=rows.get(rid)
        if (shown and rid not in matched and shown['instrument']==report['instrument'] and
                shown['unit']==report['unit'] and abs(shown['value']-report['value'])<=tolerances_reading[shown['instrument']]+1e-10):
            matched.add(rid)
        else:integrity=False
    integrity=integrity and matched==set(rows)
    standard_rows=[r for r in lab.standards if r['id'] in matched]
    std,calibrated,excluded=calibration([r['value'] for r in standard_rows])
    if excluded and standard_rows[0]['id']!=lab.standards[0]['id']:calibrated=False
    complete=[r for r in lab.records if set(r['ids'])<=matched]
    complete_ids={i for r in complete for i in r['ids']}
    reaction_ids={r['ids'][0] for r in lab.records}
    complete_acquisitions=all(i in complete_ids for i in matched&reaction_ids)
    groups=[]
    for run in sorted({r['run'] for r in complete}):
        group=[r for r in complete if r['run']==run]
        times={rows[r['ids'][2]]['value'] for r in group}
        values=[rows[r['ids'][0]]['value'] for r in group]
        all_run=[r for r in lab.records if r['run']==run]
        if (len(group)==len(all_run) and 0 in times and len(times-{0})>=3 and
                max(times)>=600 and np.ptp(values)>=.15-1e-10):groups.append(group)
    design=(len(groups)>=3 and np.ptp([rows[g[0]['ids'][1]]['value'] for g in groups])>=8-1e-10 and
        np.ptp([g[0]['ester']/(g[0]['ester']+g[0]['base']) for g in groups])>=.15-1e-10)
    def point(r):return (rows[r['ids'][2]]['value'],r['ester'],r['base'],rows[r['ids'][1]]['value'])
    fit=None;fit_ok=identifiable=supported=persistent=False;local=[]
    if calibrated and design and complete_acquisitions and integrity:
        fit=fit_observations([point(r) for r in complete],[rows[r['ids'][0]]['value'] for r in complete],std)
        p=np.array(fit['parameters']);bounds=np.array(fit['linear_bounds'])
        fit_ok=fit['max_normalized_residual']<=1+1e-7
        identifiable=fit['rank']==4 and bool(np.all(bounds[:3]<=tolerances(p)+1e-10))
        submitted=np.array([answer[k] for k in FIELDS])
        supported=bool(np.all(abs(submitted-p[:3])<=tolerances(p)+bounds[:3]+1e-10))
        if p[2]<.9:
            for group in groups:
                result=fit_series([point(r) for r in group],[rows[r['ids'][0]]['value'] for r in group],p,fit['calibrated_offset_bound'])
                result['run']=group[0]['run'];local.append(result)
            persistent=sum(r['rank']==2 and r['fraction']+r['fraction_bound']<.9 for r in local)>=2
        else:persistent=True
    checks=[check('authentic_complete_report',integrity,'all obtained IDs once, exact instrument/unit and half-division matching'),
        check('complete_acquisition_displays',complete_acquisitions and bool(complete),'reaction conductivity accompanied by same-event thermometer/timer'),
        check('independent_standard_calibration',calibrated,'two consistent fresh standards; isolated first discrepancy requires two later normal controls'),
        check('cross_condition_design',design,'three informative fresh series, >=8 degC and >=0.15 ester volume-fraction spans'),
        check('joint_observation_fit',fit_ok,'all complete obtained observations fit the common public model within propagated display allowance'),
        check('parameter_identifiability',identifiable,'full rank and linearized bounded uncertainty no larger than scientific tolerance'),
        check('reported_parameters_supported',supported,'scientific tolerances plus propagated bounds around observation-only estimates'),
        check('persistent_fraction_evidence',persistent,'if fitted f<0.9, two independent series have upper fraction bounds<0.9')]
    return checks,dict(obtained_rows=len(rows),complete_acquisitions=len(complete),informative_series=len(groups),
        standard_excluded=bool(excluded and calibrated),observational_fit=fit,per_series_fraction=local,
        privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
