"""Developer inference over supplied display rows; never reads specimen state."""
from functools import lru_cache
import numpy as np
from scipy.optimize import least_squares
from .physics import FAMILIES, voltage

KEYS = ('density_fast','density_slow','mobility_fast','mobility_slow',
        'contact_mix','offset_mv','density_middle','mobility_middle')
LIMITS = np.array([.08,.08,.08,.08,.003,.015,.08,.08])
DISPLAY_BOUND = .0005
FIT_BOUND = .001


def response(conditions, parameters, family):
    a=np.asarray(conditions,dtype=float)
    x,y=voltage(a[:,0],a[:,1],*parameters[:4],family,*parameters[4:])
    return np.r_[x,y]


def parameter_allowance(p):
    limits=LIMITS[:len(p)]*np.abs(p)
    limits[4:6]=LIMITS[4:6]
    return limits


@lru_cache(maxsize=1024)
def fit_rows(rows, families=FAMILIES):
    a=np.asarray(rows,dtype=float)
    conditions=a[:,:2]; observed=np.r_[a[:,2],a[:,3]]
    estimates=[]
    for family in families:
        initials=([1,1.3,2.2,.5,.03,0],[1.4,.9,2.7,.35,.02,0])
        lower=[.2,.2,1,.15,-.1,-2]; upper=[4,4,4,.9,.1,2]
        if family=='three_channel':
            initials=([1,1,3,.35,.03,0,1,1.1],[1.3,1.2,2.5,.5,.02,0,.6,.8],[.6,.8,3.5,.2,.04,0,1.4,1.4])
            lower+=[.2,.7]; upper+=[4,1.6]
        candidates=[]
        for initial in initials:
            f=least_squares(lambda p:response(conditions,p,family)-observed,initial,
                bounds=(lower,upper),xtol=1e-11,ftol=1e-11,gtol=1e-11,max_nfev=2000)
            if family=='three_channel' and not f.x[2]>f.x[7]>f.x[3]: continue
            candidates.append(f)
        if not candidates: continue
        fitted=min(candidates,key=lambda x:float(x.fun@x.fun))
        p=fitted.x; jac=fitted.jac
        inverse=np.linalg.pinv(jac)
        bounds=np.sum(abs(inverse),axis=1)*DISPLAY_BOUND
        maximum=float(max(abs(fitted.fun)))
        estimates.append(dict(family=family,parameters=p.tolist(),maximum_residual_mv=maximum,
            rms_mv=float(np.sqrt(np.mean(fitted.fun**2))),feasible=maximum<=FIT_BOUND+1e-12,
            rank=int(np.linalg.matrix_rank(jac)),parameter_count=len(p),linear_bounds=bounds.tolist(),
            jacobian=jac.tolist(),cost=float(fitted.fun@fitted.fun)))
    feasible=[e for e in estimates if e['feasible']]
    selected=min(feasible or estimates,key=lambda e:(e['parameter_count'] if feasible else 0,e['cost']))
    return dict(selected=selected,candidates=estimates,feasible_families=[e['family'] for e in feasible])


def propagated(field, current, estimate):
    p=np.asarray(estimate['parameters']); conditions=[[field,current]]
    derivatives=[]
    for k,value in enumerate(p):
        step=1e-5*max(abs(value),1.)
        lo=p.copy();hi=p.copy();lo[k]-=step;hi[k]+=step
        derivatives.append((response(conditions,hi,estimate['family'])-response(conditions,lo,estimate['family']))/(2*step))
    jac=np.asarray(derivatives).T
    # Preserve covariance/cancellation across nuisance and carrier parameters.
    return (np.sum(abs(jac@np.linalg.pinv(np.asarray(estimate['jacobian']))),axis=1)*DISPLAY_BOUND).tolist()
