"""Inference from public, quantized noisy positions; no access to hidden parameters."""
import numpy as np
from scipy.optimize import least_squares
from .validation import trajectory
RESIDUAL_M=.001

def fit_family(rows,velocity=False):
    if not rows:return None
    def residual(p):
        mu=p[0];c=p[1] if velocity else 0.
        return np.concatenate([trajectory(r['commanded_angle_deg'],r['t_s'],mu,c)[0]-np.asarray(r['position_m']) for r in rows])
    solution=least_squares(residual,[.3,.12] if velocity else [.3],bounds=([.05,0.] if velocity else [.05],[.8,.6] if velocity else [.8]),
        ftol=1e-11,xtol=1e-11,gtol=1e-11,diff_step=1e-4,max_nfev=150)
    errors=residual(solution.x);rank=int(np.linalg.matrix_rank(solution.jac))
    bound=np.sum(abs(np.linalg.pinv(solution.jac))*RESIDUAL_M,axis=1)
    maxima=[float(np.max(abs(errors[i*10:(i+1)*10]))) for i in range(len(rows))]
    return dict(parameters=solution.x.tolist(),maximum_residual_m=max(maxima),per_trial_maximum_m=maxima,
        residual_sse=float(errors@errors),rank=rank,local_bounds=bound.tolist(),supported=bool(rank==len(solution.x) and max(maxima)<=RESIDUAL_M+1e-12))

def fit_dynamic(rows):
    if not rows:return dict(selected_model='inconclusive',constant=None,velocity=None)
    constant=fit_family(rows);velocity=fit_family(rows,True)
    independent=[dict(trial_id=r['trial_id'],angle_deg=r['commanded_angle_deg'],maximum_residual_m=fit_family([r])['maximum_residual_m']) for r in rows]
    excluding={r['angle_deg'] for r in independent if r['maximum_residual_m']>RESIDUAL_M+1e-12}
    revised=velocity['supported'] and len(excluding)>=2
    selected='coulomb' if constant['supported'] and not revised else 'velocity_dependent' if revised and not constant['supported'] else 'inconclusive'
    speeds=[(r['position_m'][-1]-r['position_m'][0])/(r['t_s'][-1]-r['t_s'][0]) for r in rows]
    return dict(selected_model=selected,constant=constant,velocity=velocity,independent_constant_fits=independent,
        mu_k=constant['parameters'][0],mu_0=velocity['parameters'][0],velocity_coefficient_s_per_m=velocity['parameters'][1],
        speed_span_m_s=float(np.ptp(speeds)),distinct_condition_count=len({(r['mass_g'],r['commanded_angle_deg']) for r in rows}))
