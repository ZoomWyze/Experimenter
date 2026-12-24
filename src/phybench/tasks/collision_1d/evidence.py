"""Acquired displays and independent replicated physical fits."""
import math
import numpy as np
from phybench.core.outcomes import check
from .design import check_design
from .metrics import analyze_collision_trial,fit_drag,fit_impulse,fit_restitution,momentum_covariance
from .evaluator import READING_TOLERANCES
def exposed_anomaly(lab):
    identifier=lab.evaluation_truth()['anomaly_event_id']
    return identifier if any(identifier==e['event_id'] for t in lab.obtained_records()['trials'] for e in t['events']) else None
def assess_evidence(lab,answer):
    obtained=lab.obtained_records()
    displayed={(r['instrument'],r['reading_id']):r for r in lab.displayed_measurements()}
    matched=set();integrity=True
    for row in answer['measurements']:
        if not isinstance(row,dict):integrity=False;continue
        key=(row.get('instrument'),row.get('reading_id'))
        if not all(isinstance(x,str) for x in key):integrity=False;continue
        shown=displayed.get(key);value=row.get('value')
        valid=(shown is not None and key not in matched and type(value) in (int,float)
            and math.isfinite(value) and row.get('unit')==shown['unit']
            and abs(value-shown['value'])<=READING_TOLERANCES.get(key[0],0)+1e-12)
        if valid:matched.add(key)
        else:integrity=False
    masses=[r for r in obtained['mass_calibrations'] if ('mass',r['reading_id']) in matched]
    coasts=[r for r in obtained['coast_calibrations'] if all(('coast',f"{r['calibration_id']}:{i}") in matched for i in range(len(r['samples']))) ]
    trials=[r for r in obtained['trials'] if all(len(e['beam_times_s'])==2 and all(('photogates',f"{e['event_id']}:{i}") in matched for i in (0,1)) for e in r['events'])]
    drag=fit_drag(coasts);measured={r['mass_g']:r['measured_mass_kg'] for r in masses};rows=[]
    if drag['valid']:
        for trial in trials:
            if not all(trial[k] in measured for k in ('mass_a_g','mass_b_g')):continue
            rows.append(analyze_collision_trial(trial,mass_a_kg=measured[trial['mass_a_g']],mass_b_kg=measured[trial['mass_b_g']],
                gate_spacing_m=.1,a_drag_m_s2=drag['a_drag_m_s2'],drag_se_m_s2=drag['se_m_s2']))
    ids=set(answer['anomaly_event_ids']);clean=[r for r in rows if not ids.intersection(r['event_ids'])]
    clean_trials=[r for r in trials if not ids.intersection(e['event_id'] for e in r['events'])]
    design=check_design(clean_trials,coasts,masses);restitution=fit_restitution(clean);impulse=fit_impulse(clean)
    fault=exposed_anomaly(lab);repeat_ok=True
    if fault:
        original=next((r for r in rows if fault in r['event_ids']),None);repeat_ok=False
        if original:
            repeats=[r for r in clean if r['condition_key']==original['condition_key'] and r['trial_id']>original['trial_id']]
            if len(repeats)>=2:
                covariance=momentum_covariance([original]+repeats);contrast=np.array([1.]+[-1/len(repeats)]*len(repeats))
                delta=abs(original['delta_p_kg_m_s']-float(np.mean([r['delta_p_kg_m_s'] for r in repeats])))
                first,second=repeats[-2:];c=momentum_covariance([first,second]);w=np.array([1.,-1.])
                repeat_ok=bool(delta>3*math.sqrt(float(contrast@covariance@contrast)) and abs(first['delta_p_kg_m_s']-second['delta_p_kg_m_s'])<=3*math.sqrt(float(w@c@w)))
    support=pattern=loo=False
    if impulse['valid'] and restitution['valid']:
        j=impulse['estimate'];se=impulse['se'];e=restitution['estimate']
        support=(1.95996398454*restitution['se']<=.05 and abs(answer['recovery_coefficient']-e)<=max(.05,.1*abs(e))+1.95996398454*restitution['se']+1e-12
            and abs(answer['external_impulse_n_s']-j)<=max(.005,.2*abs(j))+2.576*se+1e-12)
        if abs(lab.evaluation_truth()['external_impulse_n_s'])<1e-12:
            pattern=bool(-.008<=j-2.576*se and j+2.576*se<=.008);loo=True
        else:
            pattern=bool(abs(j)>=5*se and all(abs(impulse[k])<=3.291*s for k,s in zip(('mass_slope','speed_slope'),impulse['slope_standard_errors'])))
            loo=True
            for index in range(len(clean)):
                fit=fit_impulse(clean[:index]+clean[index+1:])
                if not fit['valid'] or fit['estimate']*j<=0 or abs(fit['estimate']-j)>max(.005,3.291*se):loo=False;break
    checks=[check('authentic_complete_report',integrity and bool(matched)),check('calibrated_drag',drag['valid'] and drag.get('se_m_s2',1)<=.003),
        check('identifiable_independent_design',design['valid']),check('exposed_anomaly_retained_repeated',repeat_ok),
        check('reported_parameters_supported',support),check('reproducible_momentum_pattern',pattern),check('leave_one_out_stability',loo)]
    return checks,dict(design=design,drag=drag,restitution=restitution,impulse=impulse,obtained_trial_count=len(obtained['trials']),
        retained_trial_count=len(rows),reading_accuracy=float(integrity))
