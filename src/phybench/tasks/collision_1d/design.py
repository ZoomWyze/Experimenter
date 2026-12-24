"""Identifiable designs without a prescribed factorial route."""
import numpy as np
from .contract import SUBMISSION_CONTRACT
def public_design_requirements(config):
    return {'submission_contract': SUBMISSION_CONTRACT}
def condition_key(trial):
    return (int(trial['mass_a_g']), int(trial['mass_b_g']),
            round(float(trial['configured_velocity_a_m_s']),6),
            round(float(trial['configured_velocity_b_m_s']),6))
def check_design(trials,calibrations,mass_calibrations,level=None,constraints=None):
    keys=[condition_key(t) for t in trials]; unique=set(keys)
    cells=sorted({((a+b)/1000,round(u-v,6)) for a,b,u,v in unique})
    masses={a for a,b in cells};speeds={b for a,b in cells}
    calibrated={r['mass_g'] for r in mass_calibrations}
    directions={1 if c['initial_velocity_m_s']>0 else -1 for c in calibrations}
    corr=cond=vif=None;rank=0
    if len(cells)>=3:
        x=np.array(cells)
        if np.all(x.std(axis=0)>1e-12):
            z=(x-x.mean(axis=0))/x.std(axis=0);matrix=np.column_stack([np.ones(len(x)),z])
            rank=int(np.linalg.matrix_rank(matrix));corr=float(np.corrcoef(z.T)[0,1])
            cond=float(np.linalg.cond(matrix));vif=float(1/max(1-corr*corr,1e-15))
    checks=dict(distinct_conditions=len(unique)>=6,
        mass_span=len(masses)>=2 and max(masses)-min(masses)>=.15-1e-9,
        speed_span=len(speeds)>=2 and max(speeds)-min(speeds)>=.20-1e-9,
        independent_repeats=len(keys)-len(unique)>=2,bidirectional_coasts=directions=={-1,1},
        calibrated_masses=bool(keys) and all(a in calibrated and b in calibrated for a,b,u,v in keys),
        identifiable=rank==3,correlation=corr is not None and abs(corr)<=.70+1e-9,
        condition_number=cond is not None and cond<=10,vif=vif is not None and vif<=2+1e-9)
    return dict(valid=all(checks.values()),checks=checks,distinct_conditions=len(unique),
        trials=len(keys),cells=len(cells),mass_speed_correlation=corr,condition_number=cond,vif=vif)
