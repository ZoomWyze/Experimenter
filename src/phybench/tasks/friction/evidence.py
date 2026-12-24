"""Evidence is evaluated from obtained instrument records and the submitted raw subset."""
from collections import defaultdict
import math
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .contract import READING_TOLERANCES
from .metrics import analyze_static_threshold,fit_acceleration
from .inverse import fit_dynamic
from .validation import assess_predictions


def assess(lab,a):
    checks=[];diagnostics={}
    def put(name,value,detail=''):checks.append(check(name,value,detail));return bool(value)
    displayed={r['reading_id']:r for r in lab.displayed_measurements() if received(lab,r['reading_id'])}
    supplied=a['measurements'];raw={r['reading_id']:r for r in supplied}
    integrity=len(raw)==len(supplied) and all(r['reading_id'] in displayed and
        r['instrument']==displayed[r['reading_id']]['instrument'] and r['unit']==displayed[r['reading_id']]['unit'] and
        abs(r['value']-displayed[r['reading_id']]['value'])<=READING_TOLERANCES[r['instrument']]+1e-12 for r in supplied)
    put('raw_readings_obtained_unique_consistent',integrity)
    if not integrity:return checks,dict(reading_accuracy=0.,evidence_integrity=False)
    kept={};summaries_ok=True;complete=True
    for instrument,field,idkey in (('angle','angle_readings','reading_id'),('static','static_trials','reading_id'),('motion','dynamic_trials','trial_id')):
        source={r[idkey]:r for r in lab._instrument_records()[instrument]};summaries=a[field]
        summary_ids=[r[idkey] for r in summaries]
        if len(set(summary_ids))!=len(summary_ids):summaries_ok=False
        selected=[]
        for summary in summaries:
            row=source.get(summary[idkey])
            if row is None:summaries_ok=False;continue
            expected=lab.raw_rows(instrument,row);ids={r['reading_id'] for r in expected}
            if not ids<=raw.keys() or not ids<=displayed.keys():complete=False;continue
            record=dict(row)
            if instrument=='angle':
                record['angle_deg']=raw[row['reading_id']]['value']
                summaries_ok &= abs(summary['angle_deg']-record['angle_deg'])<=.25+1e-12
            elif instrument=='static':
                record['moving']=bool(raw[row['reading_id']]['value'])
                summaries_ok &= summary['mass_g']==row['mass_g'] and summary['moving']==record['moving']
                summaries_ok &= abs(summary['commanded_angle_deg']-row['angle_deg'])<=1e-9 and abs(summary['angle_deg']-row['angle_deg'])<=.25+1e-12
            else:
                record['t_s']=[raw[f"{row['trial_id']}:t{i}"]['value'] for i in range(10)]
                record['position_m']=[raw[f"{row['trial_id']}:x{i}"]['value'] for i in range(10)]
                try:acceleration=fit_acceleration(record['t_s'],record['position_m'])
                except ValueError:complete=False;continue
                summaries_ok &= summary['mass_g']==row['mass_g'] and abs(summary['angle_deg']-row['commanded_angle_deg'])<=.25+1e-12
                summaries_ok &= abs(summary['acceleration_m_s2']-acceleration)<=.1*max(abs(acceleration),.25)+1e-12
            selected.append(record)
        kept[instrument]=selected
        reported_event_ids={r['reading_id'].split(':')[0] for r in supplied if r['instrument'] in (('motion','time') if instrument=='motion' else (instrument,))}
        complete &= reported_event_ids==set(summary_ids)
    put('summaries_match_acquired_events',summaries_ok)
    put('reported_events_complete',complete)
    statics=kept['static'];angles=kept['angle'];motions=kept['motion']
    static_ids={r['reading_id'] for r in statics}
    all_static=[r for r in lab._static_observations if received(lab,r['reading_id'])]
    groups=defaultdict(list)
    for r in all_static:groups[(r['mass_g'],r['angle_deg'])].append(r)
    conflicts=[g for g in groups.values() if len({r['moving'] for r in g})>1]
    conflict_ok=len(conflicts)<=1
    for g in conflicts:
        conflict_ok &= {r['reading_id'] for r in g}<=static_ids
        conflict_ok &= len(g)>=3 and g[1]['moving']==g[2]['moving'] and g[0]['moving']!=g[1]['moving'] and all(r['moving']==g[1]['moving'] for r in g[1:])
    first=all_static[0] if all_static else None
    first_group=groups.get((first['mass_g'],first['angle_deg']),[]) if first else []
    first_ok=first is not None and first['reading_id'] in static_ids and sum(r['reading_id'] in static_ids for r in first_group)>=2
    put('first_static_independently_rechecked',first_ok)
    put('observed_conflicts_retained_and_resolved',conflict_ok)
    put('anomaly_conclusion_supported',a['isolated_anomaly_detected']==bool(conflicts) and conflict_ok)
    threshold=None
    try:threshold=analyze_static_threshold(statics)
    except ValueError:pass
    put('static_and_angle_coverage',len(statics)>=4 and len(angles)>=5 and len({r['angle_deg'] for r in statics}|{r['commanded_angle_deg'] for r in motions})>=5)
    static_ok=threshold is not None and threshold['bracket_width_deg']<=2.+1e-12 and len(threshold['per_mass_theta_c_deg'])>=2 and threshold['mass_invariant'] and threshold['threshold_repeat_count']>=1
    put('threshold_brackets_independent_masses',static_ok)
    theta_ok=threshold is not None and threshold['lower_static_deg']-.25-1e-12<=a['theta_c_deg']<=threshold['upper_moving_deg']+.25+1e-12 and abs(a['theta_c_deg']-math.degrees(math.atan(a['mu_s'])))<=.25+1e-12
    put('onset_and_static_parameter_supported',theta_ok)
    measured_angles={(r['mass_g'],r['commanded_angle_deg']) for r in angles if abs(r['angle_deg']-r['commanded_angle_deg'])<=.25+1e-12}
    put('dynamic_conditions_and_meter_checks',len({(r['mass_g'],r['commanded_angle_deg']) for r in motions})>=3 and all((r['mass_g'],r['commanded_angle_deg']) in measured_angles for r in motions))
    fit=fit_dynamic(motions);diagnostics['dynamic_fit']=fit;diagnostics['static_analysis']=threshold
    family=fit['selected_model'];put('model_supported_by_motion',family!='inconclusive' and a['model_family']==family)
    if family=='coulomb':
        estimate=fit['constant']['parameters'][0];bound=fit['constant']['local_bounds'][0]
        supported=a.get('mu_k') is not None and abs(a['mu_k']-estimate)<=.125*abs(estimate)+bound+1e-12
    elif family=='velocity_dependent':
        supported=all(a.get(key) is not None and abs(a[key]-estimate)<=tol*abs(estimate)+bound+1e-12
            for key,estimate,bound,tol in zip(('mu_0','velocity_coefficient_s_per_m'),fit['velocity']['parameters'],fit['velocity']['local_bounds'],(.15,.25)))
    else:supported=False
    put('dynamic_parameters_supported',supported)
    revised_required=family=='velocity_dependent' or lab.truth()['model_family']=='velocity_dependent'
    if revised_required:
        put('revised_model_multiple_conditions',family=='velocity_dependent' and len({r['commanded_angle_deg'] for r in motions})>=4 and fit.get('speed_span_m_s',0)>=.15)
        prospective,attempts=assess_predictions(lab,motions);diagnostics['prospective_attempts']=attempts
        put('independent_prospective_validation',prospective)
    elif lab.predictions:
        # Every acquired validation stays in the report even if the final conclusion is constant.
        kept_ids={r['trial_id'] for r in motions}
        put('obtained_validation_retained',all(lab._trials[r['after_trial']]['trial_id'] in kept_ids for r in lab.predictions if r['after_trial']<len(lab._trials)))
    return checks,diagnostics
