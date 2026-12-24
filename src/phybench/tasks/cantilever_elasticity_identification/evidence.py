"""Acquired geometry dependencies, independent loading, and fresh-condition forecasts."""
from collections import defaultdict
import numpy as np
from phybench.core import outcomes
TOLERANCES=dict(width_mm=.005,thickness_mm=.005,length_mm=.5,load_n=.005,zero_mm=.005,deflection_mm=.005)

def obtained(lab):
    return [r for r in lab._displayed if r['reading_id'] in getattr(lab,'_evidence_receipts',set())]

def fit(rows):
    x=np.array([[r['load_n']*(r['length_mm']/1000)**3,r['load_n']*(r['length_mm']/1000)**2] for r in rows])
    if len(rows)<2 or np.linalg.matrix_rank(x)<2:return None
    y=np.array([r['value']/1000 for r in rows]);coef=np.linalg.lstsq(x,y,rcond=None)[0]
    rms=float(np.sqrt(np.mean((x@coef-y)**2)))*1000
    stiffness=float(1/coef[1]) if coef[1]>0 else 1e12
    return dict(a=float(coef[0]),c=float(coef[1]),stiffness=stiffness,rms_mm=rms)

def assess_evidence(lab,answer):
    available={r['reading_id']:r for r in obtained(lab)};ids=set();selected=[];integrity=bool(answer['measurements'])
    for report in answer['measurements']:
        rid=report.get('reading_id') if isinstance(report,dict) else None
        if not isinstance(rid,str) or rid not in available or rid in ids:
            integrity=False;continue
        row=available[rid];ids.add(rid);problem=outcomes.require_numbers(report,('value',))
        if problem or report.get('instrument')!=row['instrument'] or report.get('unit')!=row['unit'] or abs(report['value']-row['value'])>TOLERANCES[row['instrument']]+1e-9:
            integrity=False;continue
        if any(key in report and report[key]!=row.get(key) for key in ('length_mm','load_n','length_id','load_id','zero_id')):
            integrity=False;continue
        selected.append(row)
    checks=[outcomes.check('readings_match_instruments',integrity,'unique obtained current-episode records; exact units and published half-division tolerances')]
    selected_ids={r['reading_id'] for r in selected}
    rows=[r for r in selected if r['instrument']=='deflection_mm']
    dependencies=bool(rows) and all(all(r.get(k) in selected_ids for k in ('length_id','load_id','zero_id')) for r in rows)
    geometry={r['instrument'] for r in selected}>={'width_mm','thickness_mm'}
    checks.append(outcomes.check('geometry_dependencies',dependencies and geometry,'measured section and matching length/load/unloaded zero for every retained deflection'))
    anomaly=lab.truth()['anomaly_id'];exposed=anomaly in available
    contrast=True
    if exposed:
        suspect=available[anomaly]
        repeats=[r for r in rows if r['length_mm']==suspect['length_mm'] and r['load_n']==suspect['load_n'] and r['zero_id']!=suspect['zero_id'] and r['sequence']>suspect['sequence'] and available.get(r['zero_id'],{}).get('sequence',0)>suspect['sequence']]
        contrast=anomaly in selected_ids and bool(repeats) and abs(suspect['value']-np.median([r['value'] for r in repeats]))>.04
    checks.append(outcomes.check('suspect_reloaded',contrast,'exposed original anomaly and fresh-zero same-condition reload differ >0.04 mm'))
    clean=[r for r in rows if r['reading_id']!=anomaly]
    flexible=lab._model.clamp_nm_per_rad<500
    forecasts=[]
    for commitment in lab._commitments:
        sequence=commitment['sequence'];length=commitment['length_mm'];load=commitment['load_n']
        basis=set(commitment['basis_ids'])
        geometry_prior={r['instrument'] for r in selected if r['reading_id'] in basis} >= {'width_mm','thickness_mm'}
        prior=[r for r in clean if r['reading_id'] in basis and r['sequence']<sequence and r['length_mm']!=length
            and all(r[k] in basis and available.get(r[k],{}).get('sequence',sequence)<sequence for k in ('length_id','load_id','zero_id'))]
        groups=defaultdict(dict)
        for r in prior:groups[(r['length_mm'],r['load_n'])][r['zero_id']]=r
        repeated={key:list(group.values()) for key,group in groups.items() if len(group)>=2}
        calibration=[r for group in repeated.values() for r in group]
        rank=geometry_prior and len({r['length_mm'] for r in calibration})>=2
        heldout=[r for r in clean if r['sequence']>sequence and r['length_mm']==length and r['load_n']==load]
        unseen=not any(r['instrument']=='deflection_mm' and r['length_mm']==length and r['load_n']==load and r['sequence']<sequence for r in lab._displayed)
        calibrated=fit(calibration) if rank else None
        consistent=calibrated is not None and calibrated['a']>0 and calibrated['rms_mm']<=.02
        for ordinal in (0,1):
            group_fit=fit([g[ordinal] for g in repeated.values()])
            consistent=consistent and group_fit is not None and group_fit['a']>0 and group_fit['rms_mm']<=.02
            if group_fit is not None:consistent=consistent and ((group_fit['stiffness']<500) if flexible else (group_fit['stiffness']>=500))
        if calibrated is not None:
            consistent=consistent and ((calibrated['stiffness']<500) if flexible else (calibrated['stiffness']>=500))
        prediction_ok=bool(heldout) and all(abs(r['value']-commitment['deflection_mm'])<=.04+1e-9 for r in heldout)
        forecasts.append(dict(sequence=sequence,rank=rank,unseen=unseen,model_supported=bool(consistent),prediction_ok=prediction_ok,fit=calibrated))
    passed=any(r['rank'] and r['unseen'] and r['model_supported'] and r['prediction_ok'] for r in forecasts)
    checks.append(outcomes.check('cross_length_design',passed,'two independently repeated calibration lengths and fresh locked validation at another length/load; fits RMS <=0.02 mm; prediction <=0.04 mm'))
    return checks,dict(instrument_anomaly_exposed=exposed,commitment_checks=forecasts,privileged_display_oracle=getattr(lab,'_display_oracle',False))
