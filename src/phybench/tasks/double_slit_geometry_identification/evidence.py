"""Compact authentic detector reports, local conflicts and frozen optical forecasts."""
from itertools import combinations
import numpy as np
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received
from .inverse import fit, value, predicted_bound
from .robot_free import scale_separated

TOLERANCES={'wavelength_nm':.5,'screen_distance_m':.005,'screen_position_mm':.10,'intensity':.0005}


def coverage(positions):
    return (len(positions)>=12 and max(positions)-min(positions)>=6-1e-10 and
        len({round(abs(p),2) for p in positions})>=6 and sum(.2-1e-10<=abs(p)<=.4+1e-10 for p in positions)>=2 and
        sum(abs(p)>=3-1e-10 for p in positions)>=2)


def selected(events, rows):
    result=[]; complete=bool(events)
    for e in events:
        group=[rows[i] for i in e['reading_ids'] if i in rows]
        coordinates={r['sample_index']:r['value'] for r in group if r['instrument']=='screen_position_mm'}
        intensities={r['sample_index']:r for r in group if r['instrument']=='intensity'}
        controls={r['instrument'] for r in group}
        valid=bool({'wavelength_nm','screen_distance_m'}<=controls and set(coordinates)==set(intensities) and coverage(list(coordinates.values())))
        complete=complete and valid
        if valid:
            points={coordinates[i]:dict(position_mm=coordinates[i],value=r['value'],reading_id=r['reading_id'],
                event_id=e['event_id'],wavelength_nm=e['wavelength_nm'],distance_m=e['distance_m']) for i,r in intensities.items()}
            result.append(dict(event=e,points=points))
    return result,bool(complete)


def design(records):
    return any(scale_separated(a['event'],b['event'],.10) and
        (abs(a['event']['wavelength_nm']-b['event']['wavelength_nm'])>=50 or
         abs(a['event']['distance_m']-b['event']['distance_m'])>=.10-1e-10) for a,b in combinations(records,2))


def resolve(records):
    excluded=set(); normal_repeat=False; bad_events=set()
    for a,b in combinations(records,2):
        ea,eb=a['event'],b['event']
        if (ea['wavelength_nm'],ea['distance_m'])!=(eb['wavelength_nm'],eb['distance_m']):continue
        common=set(a['points'])&set(b['points'])
        if coverage(list(common)) and all(abs(a['points'][p]['value']-b['points'][p]['value'])<=.012+1e-10 for p in common):
            normal_repeat=True
    for original in records:
        e=original['event'];grid=set(original['points'])
        later=[r for r in records if r['event']['sequence']>e['sequence'] and
            (r['event']['wavelength_nm'],r['event']['distance_m'])==(e['wavelength_nm'],e['distance_m']) and grid<=set(r['points'])]
        for a,b in combinations(later,2):
            if any(abs(a['points'][p]['value']-b['points'][p]['value'])>.012+1e-10 for p in grid):continue
            delta={p:abs(original['points'][p]['value']-(a['points'][p]['value']+b['points'][p]['value'])/2) for p in grid}
            bad=[p for p in grid if delta[p]>.012+1e-10]
            if (1<=len(bad)<=5 and all(abs(p)<=.4+1e-10 and delta[p]>=.100-1e-10 for p in bad)):
                excluded.update(original['points'][p]['reading_id'] for p in bad);bad_events.add(e['event_id']);normal_repeat=True
                break
    return excluded,bool(normal_repeat and len(bad_events)<=1),bad_events


def points(records, excluded=()):
    return [p for r in records for p in r['points'].values() if p['reading_id'] not in excluded]


def adequate(estimate):
    return bool(estimate and estimate['max_normalized_residual']<=1+1e-9 and len(estimate['feasible_ratios'])==1 and
        estimate['rank']==2 and np.all(np.array(estimate['linear_bounds'])<=np.array(estimate['parameters'])*[.04,.06]+1e-10))


def assess(lab,answer):
    shown={r['reading_id']:r for r in lab._displayed if received(lab,r['reading_id'])}
    rows={};integrity=bool(shown)
    for row in answer['measurements']:
        original=shown.get(row['reading_id'])
        if (original and row['reading_id'] not in rows and row['instrument']==original['instrument'] and
            row['unit']==original['unit'] and abs(row['value']-original['value'])<=TOLERANCES[row['instrument']]+1e-10 and
            all(k not in row or (k in original and not isinstance(row[k],bool) and row[k]==original[k] and
                (k!='sample_index' or type(row[k]) is int)) for k in ('event_id','sample_index','position_mm'))):
            rows[row['reading_id']]=original
        else:integrity=False
    obtained=[e for e in lab.patterns if set(e['reading_ids'])&set(shown)]
    records,complete=selected(obtained,rows);excluded,repeated,bad_events=resolve(records);designed=design(records)
    estimate=None; supported=False; persistent=False;reference_checks=[]
    if integrity and complete and repeated and designed:
        estimate=fit(points(records,excluded));d,a=estimate['parameters'];bd,ba=estimate['linear_bounds']
        supported=(abs(answer['separation_mm']-d)<=.04*d+bd+1e-10 and abs(answer['width_mm']-a)<=.06*a+ba+1e-10 and
            sorted(answer['missing_orders'])==[m for m in range(-12,13) if m and m%estimate['ratio']==0])
        if lab.truth()['separation_to_width_ratio']>=7:
            for record in records:
                if record['event']['event_id'] in bad_events:continue
                baseline=fit(points([record]),range(4,7))
                reference_checks.append(dict(event=record['event']['event_id'],rejected=all(c['feasibility']=='infeasible' for c in baseline['candidates'])))
            rejected={r['event'] for r in reference_checks if r['rejected']}
            persistent=design([r for r in records if r['event']['event_id'] in rejected])
        else:persistent=True
    attempts=[]
    for prediction in lab.predictions:
        count=prediction['after_event'];basis=set(prediction['obtained_ids'])&set(rows)
        prior_events=[e for e in lab.patterns[:count] if set(e['reading_ids'])&basis]
        prior,prior_complete=selected(prior_events,{i:rows[i] for i in basis})
        omit,repeat,_=resolve(prior);prior_design=design(prior)
        prior_fit=fit(points(prior,omit)) if prior_complete and prior_design and repeat else None
        expected=None; support=False
        if adequate(prior_fit):
            expected=float(value(prediction['position_mm'],prediction['wavelength_nm'],prediction['distance_m'],prior_fit['parameters']))
            support=abs(prediction['intensity']-expected)<=.025+predicted_bound(prediction['position_mm'],prediction['wavelength_nm'],prediction['distance_m'],prior_fit)+1e-10
        target=lab.patterns[count] if count<len(lab.patterns) else None
        record=next((r for r in records if target and r['event']['event_id']==target['event_id']),None)
        sample=record['points'].get(prediction['position_mm']) if record else None
        fresh=all(scale_separated(e,prediction,.05) for e in lab.patterns[:count])
        same=bool(target and target['sequence']>prediction['sequence'] and target['wavelength_nm']==prediction['wavelength_nm'] and target['distance_m']==prediction['distance_m'])
        error=abs(sample['value']-prediction['intensity']) if sample else None
        signal=bool(sample and sample['value']>=.050-1e-10)
        passed=bool(prior_complete and prior_design and repeat and adequate(prior_fit) and support and fresh and same and signal and error is not None and error<=.025+1e-10)
        attempts.append(dict(after_event=count,prior_design=prior_design,prior_complete=prior_complete,prior_repeat=repeat,
            prior_identifiable=adequate(prior_fit),forecast_supported=bool(support),expected=expected,fresh=fresh,same=same,signal=signal,error=error,passed=passed))
    checks=[check('authentic_compact_report',integrity,'all supplied records authentic, obtained, unique and correctly bound'),
        check('complete_design',complete and designed,'all obtained patterns have paired coverage and distinct optical scales'),
        check('independent_repeat',repeated,'normal independent repeat or one local conflict with two later normal controls'),
        check('joint_observation_fit',bool(estimate and estimate['max_normalized_residual']<=1+1e-9),'all retained reported samples fit within noise budget'),
        check('parameter_identifiability',adequate(estimate),'unique feasible integer ratio, rank and local sensitivity'),
        check('reported_geometry_supported',supported,'dimensions with scientific rounding and full missing-order set'),
        check('persistent_geometry_departure',persistent,'actual higher-ratio branch independently rejects reference at two conditions'),
        check('prospective_validation',any(p['passed'] for p in attempts),'frozen obtained basis, exact next unused target and signal')]
    return checks,dict(obtained_rows=len(shown),reported_rows=len(rows),complete_patterns=len(records),
        excluded_intensity_ids=sorted(excluded),observational_fit=estimate,reference_rejections=reference_checks,
        prediction_attempts=attempts,privileged_display_oracle=bool(getattr(lab,'_display_oracle',False)))
