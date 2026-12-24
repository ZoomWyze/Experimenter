"""Analytic dynamics and recoverable pre-release quantitative commitments."""
import copy
import math
import numpy as np
from phybench.robot_free.evidence_receipts import received
FIELDS={'angle_deg','position_at_0_2_s_m','position_at_0_4_s_m'}

def trajectory(angle, time, mu, coefficient):
    t=np.asarray(time,dtype=float)
    theta=math.radians(float(angle));a=max(0.,9.81*(math.sin(theta)-mu*math.cos(theta)))
    k=9.81*coefficient*math.cos(theta)
    if abs(k)<1e-7:
        # Continuous small-k limit avoids cancellation in the least-squares Jacobian.
        return a*t*t*(.5-k*t/6+k*k*t*t/24),a*t*(1-k*t/2+k*k*t*t/6)
    return a*(t/k+np.expm1(-k*t)/(k*k)),a*(-np.expm1(-k*t))/k

def position(angle,time,mu,coefficient):
    return float(trajectory(angle,time,mu,coefficient)[0])

def prepare(lab,value):
    from phybench.core.outcomes import require_numbers
    if not isinstance(value,dict) or set(value)!=FIELDS:raise ValueError('prediction JSON requires exactly the three documented fields')
    problem=require_numbers(value,FIELDS)
    if problem:raise ValueError(problem)
    if not 0<=value['angle_deg']<=45 or any(not 0<=value[k]<=1 for k in FIELDS-{'angle_deg'}):raise ValueError('prediction is outside the instrument range')
    if lab._status in ('released','running','window_ready'):raise ValueError('lock before a fresh release')
    if lab.predictions and lab.predictions[-1]['after_trial']==len(lab._trials):raise ValueError('acquire the pending target before revising')
    if any(abs(value['angle_deg']-r['commanded_angle_deg'])<1.-1e-10 for r in lab._trials):raise ValueError('target must be at least 1 deg from every previously acquired dynamic angle')
    ids={r['reading_id'] for r in lab.displayed_measurements() if received(lab,r['reading_id'])}
    basis=[r for r in lab._trials if {v['reading_id'] for v in lab.raw_rows('motion',r)}<=ids]
    if len({r['commanded_angle_deg'] for r in basis})<3:raise ValueError('obtain three complete distinct-angle motion windows before locking')
    lab.predictions.append(dict(prediction=copy.deepcopy(value),after_trial=len(lab._trials),lock_sequence=lab._sequence+1,
        obtained_ids=sorted(ids),basis_trial_ids=[r['trial_id'] for r in basis]))

def assess_predictions(lab,retained):
    from .inverse import fit_dynamic
    kept={r['trial_id']:r for r in retained};attempts=[];required=[]
    calls=[r for r in lab.transcript if r['type']=='tool_call' and r['name']=='release_block']
    for row in lab.predictions:
        index=row['after_trial'];target=lab._trials[index] if index<len(lab._trials) else None
        if target:required.append(target['trial_id'])
        basis=[kept[rid] for rid in row['basis_trial_ids'] if rid in kept]
        ok=len({r['commanded_angle_deg'] for r in basis})>=3
        fit=fit_dynamic(basis) if ok else None
        ok=ok and fit['selected_model']=='velocity_dependent'
        pred=row['prediction']
        if ok:
            ok=all(abs(pred[key]-position(pred['angle_deg'],t,fit['mu_0'],fit['velocity_coefficient_s_per_m']))<=.025+1e-12
                for t,key in ((.2,'position_at_0_2_s_m'),(.4,'position_at_0_4_s_m')))
        target_sequence=getattr(lab,'_motion_sequences',{}).get(target['trial_id'],math.inf) if target else math.inf
        released=any(row['lock_sequence']<c['sequence']<target_sequence for c in calls)
        ok=ok and target is not None and target['trial_id'] in kept and released
        if ok:
            r=kept[target['trial_id']]
            ok=abs(r['commanded_angle_deg']-pred['angle_deg'])<=.05+1e-12 and r['t_s'][-1]>=.4
            ok=ok and all(abs(pred[key]-float(np.interp(t,r['t_s'],r['position_m'])))<=.025+1e-12
                for t,key in ((.2,'position_at_0_2_s_m'),(.4,'position_at_0_4_s_m')))
        attempts.append(dict(target_id=target['trial_id'] if target else None,passed=bool(ok)))
    return bool(attempts) and any(a['passed'] for a in attempts) and all(rid in kept for rid in required),attempts

def validated(lab,retained):return assess_predictions(lab,retained)[0]
