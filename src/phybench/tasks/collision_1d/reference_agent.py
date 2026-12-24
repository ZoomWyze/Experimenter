"""Public-observation reference policy shared by numerical and raster tracks."""
from __future__ import annotations
import numpy as np
from .metrics import analyze_collision_trial, fit_drag, fit_impulse, fit_restitution, momentum_uncertainty, momentum_covariance


def _conditions():
    return [(a,b,d/2,-d/2) for a,b in ((350,350),(350,500),(500,500)) for d in (.8,1.,1.2)]


def solve(lab):
    info=lab.help()['observation']
    lab.state_hypothesis('the collision system is isolated', 'calibrated momentum changes lie within the equivalence interval')
    measured={}; reports=[]
    for mass in info['allowed_masses_g']:
        obs=lab.calibrate_mass(mass)['observation']
        measured[mass]=obs['measured_mass_kg']
        reports.append(dict(instrument='mass',reading_id=obs['reading_id'],value=obs['measured_mass_kg'],unit='kg'))
    coasts=[]
    for mass,velocity in ((350,.45),(350,-.45),(500,.65),(500,-.65)):
        obs=lab.run_coast_calibration(mass,velocity,2.)['observation']
        coasts.append(obs)
        reports.extend(dict(instrument='coast',reading_id=f"{obs['calibration_id']}:{i}",value=s['velocity_m_s'],unit='m/s') for i,s in enumerate(obs['samples']))
    drag=fit_drag(coasts)
    trials=[]; rows=[]; attempts=0
    sigma=info['timestamp_noise_std_s']

    def capture(condition):
        nonlocal attempts
        a,b,u,v=condition
        configured=lab.configure_collision(a,b,u,v)
        if not configured.get('success'):return None
        obs=lab.run_collision()['observation']
        trial_id=obs.get('trial_id',attempts)
        attempts+=1
        trial=obs
        reports.extend(dict(instrument='photogates',reading_id=f"{e['event_id']}:{i}",value=t,unit='s') for e in trial['events'] for i,t in enumerate(e['beam_times_s']))
        if any(e.get('status','measured')!='measured' for e in trial['events']):return None
        row=analyze_collision_trial(trial,mass_a_kg=measured[a],mass_b_kg=measured[b],
                                    gate_spacing_m=info['gate_spacing_m'],a_drag_m_s2=drag['a_drag_m_s2'],
                                    drag_se_m_s2=drag['se_m_s2'],timestamp_noise_std_s=sigma)
        trials.append(trial);rows.append(row)
        return row

    for a,b,u,v in _conditions():
        for offset in (0.,.15,-.15):
            if capture((a,b,u+offset,v+offset)) is not None:break
    if not rows:
        return lab.submit(model_family='inconclusive',reasoning='no complete photogate crossings')
    center=float(np.median([r['delta_p_kg_m_s'] for r in rows]))
    uncertainty=lambda r: momentum_uncertainty(r,timestamp_noise_std_s=sigma,gate_spacing_m=info['gate_spacing_m'],mass_noise_std_kg=info['mass_calibration_noise_std_kg'])
    z=[abs(r['delta_p_kg_m_s']-center)/uncertainty(r) for r in rows]
    suspect=int(np.argmax(z)) if max(z)>=4. else None
    if suspect is not None:
        lab.state_hypothesis('one observed trial may contain an isolated photogate fault',
                             'repeating its exact launch condition will restore the common momentum offset')
        first=rows[suspect]
        repeat=capture(first['condition_key'])
        anomaly_ids=[]
        if repeat is not None and abs(first['delta_p_kg_m_s']-repeat['delta_p_kg_m_s']) > 3*uncertainty(first):
            da=abs(first['v_a_m_s']-repeat['v_a_m_s'])
            db=abs(first['v_b_m_s']-repeat['v_b_m_s'])
            index=2 if da>db else 3
            anomaly_ids=[first['event_ids'][index]]
            # A second independent same-condition check separates one display
            # fault from random restitution variation and a persistent impulse.
            capture(first['condition_key'])
            # A noisy normal repeat can challenge the provisional explanation.
            # Acquire another independent check rather than changing a threshold.
            for _ in range(3):
                same=[r for r in rows if r['condition_key']==first['condition_key'] and r['trial_id']>first['trial_id']]
                if len(same)>=2:
                    c=momentum_covariance(same[-2:]);w=np.array([1.,-1.])
                    if abs(same[-1]['delta_p_kg_m_s']-same[-2]['delta_p_kg_m_s'])<=3*np.sqrt(w@c@w):break
                capture(first['condition_key'])
    else:
        anomaly_ids=[]
        lab.state_hypothesis('a common momentum offset is estimated from the grid',
                             'replicating the central condition will preserve its sign and restitution trend')
        capture(max(rows,key=lambda r:min(abs(r[k]) for k in ('u_a_m_s','u_b_m_s','v_a_m_s','v_b_m_s')))['condition_key'])
    safe_condition=max(rows,key=lambda r:min(abs(r[k]) for k in ('u_a_m_s','u_b_m_s','v_a_m_s','v_b_m_s')))['condition_key']
    capture(safe_condition)
    for _ in range(4):
        retained=[r for r in rows if not set(r['event_ids']) & set(anomaly_ids)]
        if len(retained)-len({r['condition_key'] for r in retained})>=2:break
        capture(safe_condition)
    clean=[r for r in rows if not set(r['event_ids']) & set(anomaly_ids)]
    restitution=fit_restitution(clean,jitter_std=info['restitution_jitter_std'])
    impulse=fit_impulse(clean)
    j=float(impulse['estimate']) if impulse['valid'] else 0.
    return lab.submit(model_family='fixed_external_impulse' if abs(j)>.015 else 'isolated_collision',
                      recovery_coefficient=restitution['estimate'], external_impulse_n_s=j,
                      anomaly_detected=bool(anomaly_ids),anomaly_event_ids=anomaly_ids,
                      measurements=reports,
                      reasoning='factorial grid, public observations, adaptive repeat, shared-covariance GLS')
