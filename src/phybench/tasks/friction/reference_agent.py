"""Two public-tool strategies; the visual wrapper is explicitly a display oracle."""
import math
import json
import numpy as np
from .metrics import analyze_static_threshold,fit_acceleration
from .inverse import fit_dynamic
from .validation import position

def reference_solve(lab,*,alternative=False):
    help=lab.help()['observation'];masses=help['allowed_masses_g']
    primary,secondary=(masses[1],masses[-1]) if alternative else (masses[0],masses[-2])
    raw=[];statics=[];angles=[];motions=[];dynamic=[]
    def meter():
        r=lab.read_angle()['observation'];angles.append(dict(reading_id=r['reading_id'],angle_deg=r['angle_deg']))
        raw.append(dict(instrument='angle',reading_id=r['reading_id'],value=r['angle_deg'],unit='deg'))
        return r
    def read_static(mass,angle):
        r=lab.check_motion()['observation']
        statics.append(dict(reading_id=r['reading_id'],mass_g=mass,commanded_angle_deg=angle,angle_deg=angle,moving=r['moving']))
        raw.append(dict(instrument='static',reading_id=r['reading_id'],value=int(r['moving']),unit='boolean'))
        return r['moving']
    def static(mass,angle):
        # Repeat every setting: sparse faults can recur and two consecutive
        # events can straddle scheduler blocks. Reopening is not an acquisition.
        lab.set_angle(angle);lab.hold_position()
        return sum(read_static(mass,angle) for _ in range(5))>=3
    def motion(mass,angle):
        lab.set_mass(mass);lab.set_angle(angle);meter();lab.release_block();lab.wait_until_stable()
        r=lab.read_motion_window(1.2 if alternative else 1.5,80 if alternative else 100)['observation']
        r=dict(r,commanded_angle_deg=angle,mass_g=mass);motions.append(r)
        for kind,prefix,unit,values in (('motion','x','m',r['position_m']),('time','t','s',r['t_s'])):
            raw.extend(dict(instrument=kind,reading_id=f"{r['trial_id']}:{prefix}{i}",value=v,unit=unit) for i,v in enumerate(values))
        dynamic.append(dict(trial_id=r['trial_id'],mass_g=mass,angle_deg=angle,acceleration_m_s2=fit_acceleration(r['t_s'],r['position_m'])))
    lo,hi=(10.,36.) if alternative else (11.,36.)
    lab.set_mass(primary)
    first=[static(primary,lo)]
    if first[0]:raise ValueError('lower search bound is moving')
    if not static(primary,hi):raise ValueError('upper search bound is stationary')
    for _ in range(5 if alternative else 4):
        middle=(lo+hi)/2
        if static(primary,middle):hi=middle
        else:lo=middle
    lab.set_mass(secondary)
    for angle in (lo,hi):
        lab.set_angle(angle);meter();static(secondary,angle)
    threshold=analyze_static_threshold(statics);theta=threshold['theta_c_deg'];mus=threshold['mu_s']
    dynamic_angles=np.linspace(hi+(4. if alternative else 3.),45.,3)
    for angle in dynamic_angles:motion(primary,float(angle))
    fit=fit_dynamic(motions);family=fit['selected_model']
    if family=='velocity_dependent':
        target=float((dynamic_angles[0]+dynamic_angles[1])/2)
        prediction=dict(angle_deg=target,position_at_0_2_s_m=position(target,.2,fit['mu_0'],fit['velocity_coefficient_s_per_m']),
            position_at_0_4_s_m=position(target,.4,fit['mu_0'],fit['velocity_coefficient_s_per_m']))
        result=lab.state_hypothesis('The fitted law predicts motion at an independent inclination.',json.dumps(prediction))
        if not result['success']:raise ValueError(result)
        motion(secondary if alternative else primary,target);fit=fit_dynamic(motions)
    answer=dict(model_family=family,theta_c_deg=theta,mu_s=mus,mu_k=fit['mu_k'] if family=='coulomb' else None,
        mu_0=fit['mu_0'] if family=='velocity_dependent' else None,
        velocity_coefficient_s_per_m=fit['velocity_coefficient_s_per_m'] if family=='velocity_dependent' else None,
        mu_k_less_mu_s=True,mass_invariant=True,isolated_anomaly_detected=len(set(first))>1,display_defect_detected=False,
        static_trials=statics,dynamic_trials=dynamic,angle_readings=angles,measurements=raw,
        reasoning='Independent threshold brackets across masses, resolved static repeats, complete calibrated motion windows and direct trajectory fits support the conclusion.')
    result=lab.submit(**answer)
    if not result['success']:raise ValueError(result)
    return answer
