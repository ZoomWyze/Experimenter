"""Finite-domain multi-start numerical response fits; no arbitrary-circuit uniqueness claim."""
import copy
from functools import lru_cache
import numpy as np
from scipy.optimize import least_squares
from .model import impedance
KEYS=('rs','rct','capacitance_uf','sigma','tau')
ALLOWANCE=.051
LIMITS=np.array([.08,.08,.10,.10,.15])

def response(f,parameters):return impedance(f,*parameters)
def vector(f,p,z):
    delta=response(f,p)-z
    return np.r_[delta.real,delta.imag]

@lru_cache(maxsize=512)
def _fit(data,families):
    f=np.array([q[0] for q in data]);z=np.array([complex(q[1],q[2]) for q in data]);candidates=[]
    for family in families:
        finite=family=='finite_transmissive';n=5 if finite else 4
        lo=np.log([3,40,5,20]+([.1] if finite else []));hi=np.log([80,800,200,350]+([12] if finite else []))
        def expand(x):return np.r_[np.exp(x),[] if finite else [0.]]
        def residual(x):return vector(f,expand(x),z)
        fits=[]
        for scale,tau in ((1.,.15),(1.,.6),(1.,2.),(1.,6.),(.65,10.),(1.4,.3)) if finite else ((1.,0.),(.65,0.),(1.4,0.)):
            start=np.clip(np.log([20,220,50,100]+([tau] if finite else []))+np.r_[np.log(scale)*np.ones(4),[0.] if finite else []],lo+1e-10,hi-1e-10)
            r=least_squares(residual,start,bounds=(lo,hi),max_nfev=180,ftol=1e-10,xtol=1e-10,gtol=1e-10)
            fits.append(r)
        r=min(fits,key=lambda q:float(q.fun@q.fun));x=r.x
        if np.max(abs(residual(x)))>ALLOWANCE:
            # A least-squares optimum may violate one quantization interval even
            # when a neighboring parameter vector explains every displayed point.
            def excess(x):
                rr=residual(x);return np.sign(rr)*np.maximum(abs(rr)-.0501,0.)/ALLOWANCE
            feasible=least_squares(excess,x,bounds=(lo,hi),max_nfev=180,ftol=1e-12,xtol=1e-12,gtol=1e-12)
            if np.max(abs(residual(feasible.x)))<np.max(abs(residual(x))):x=feasible.x
        p=expand(x);rr=residual(x);jac=[]
        for i in range(n):
            delta=np.eye(5)[i]*p[i]*1e-5
            jac.append((vector(f,p+delta,z)-vector(f,p-delta,z))/(2*delta[i]))
        jac=np.column_stack(jac);bound=abs(np.linalg.pinv(jac))@np.full(2*len(f),ALLOWANCE)
        candidates.append(dict(family=family,parameters=p.tolist(),loss=float(rr@rr),
            max_component_residual=float(np.max(abs(rr))),feasible=bool(np.max(abs(rr))<=ALLOWANCE+1e-10),
            rank=int(np.linalg.matrix_rank(jac)),linear_bounds=np.r_[bound,[] if finite else [0.]].tolist(),
            multistart_count=len(fits)))
    good=[c for c in candidates if c['feasible']];best=min(good or candidates,key=lambda c:c['loss'])
    return {**best,'feasible_families':[c['family'] for c in good],'candidates':candidates}

def fit(points,families=('semi_infinite','finite_transmissive')):
    return copy.deepcopy(_fit(tuple((float(f),float(complex(z).real),float(complex(z).imag)) for f,z in points),tuple(families)))

def propagated(f,estimate):
    p=np.array(estimate['parameters']);derivatives=[]
    for i in range(5):
        if i==4 and p[i]==0:derivatives.append(0j);continue
        delta=np.eye(5)[i]*p[i]*1e-5
        derivatives.append((response(f,p+delta)-response(f,p-delta))/(2*delta[i]))
    j=np.array(derivatives)
    return np.array([abs(j.real)@estimate['linear_bounds'],abs(j.imag)@estimate['linear_bounds']])
