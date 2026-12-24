"""Finite-domain, joint calibrated progress fits with quantization bounds."""
import copy
from functools import lru_cache
import numpy as np
from scipy.optimize import least_squares
from .model import product
KEYS=('vmax','km','ki','ks','rho','blank','gain')
LIMITS=np.array([.08,.10,.12,.12,0.,0.,0.])
ALLOWANCE=.000051


def response(data,p):
    data=np.asarray(data,float);kind,s,i,t=data[:,:4].T
    return p[5]+p[6]*np.where(kind==0,s,product(np.maximum(s,.00001),i,t,*p[:3],p[4],p[3]))


def jacobian(data,p):
    data=np.asarray(data,float);kind,s,i,t=data[:,:4].T;kin=kind==1
    pp=product(np.maximum(s,.00001),i,t,*p[:3],p[4],p[3]);den=p[2]+p[4]*i
    aa=p[1]*(p[2]+i)/den;log=np.log(s.clip(.00001)/np.maximum(s-pp,1e-15))
    d=aa/np.maximum(s-pp,1e-15)+1+(s-pp)/p[3]
    j=np.zeros((len(data),7));j[:,5]=1.;j[:,6]=np.where(kin,pp,s)
    j[:,0]=p[6]*t/60/d
    j[:,1]=-p[6]*(p[2]+i)/den*log/d
    j[:,2]=-p[6]*p[1]*i*(p[4]-1)/den**2*log/d
    j[:,3]=p[6]*(s*pp-pp*pp/2)/p[3]**2/d
    j[:,4]=p[6]*p[1]*i*(p[2]+i)/den**2*log/d
    j[~kin,:5]=0
    return j


@lru_cache(maxsize=512)
def _fit(data,families):
    array=np.array(data);observed=array[:,4];candidates=[]
    for family in families:
        partial=family=='partial_competitive';indices=[0,1,2,3]+([4] if partial else [])+[5,6]
        lo=np.r_[np.log([.003,.05,.05,.2]),[.1] if partial else [],-.02,np.log(5.)]
        hi=np.r_[np.log([.08,3,3,10]),[.8] if partial else [],.08,np.log(15.)]
        def expand(x):return np.r_[np.exp(x[:4]),x[4] if partial else 0.,x[-2],np.exp(x[-1])]
        def residual(x):return (response(array,expand(x))-observed)/ALLOWANCE
        def deriv(x):
            p=expand(x);j=jacobian(array,p)[:,indices];scale=p[indices].copy();scale[-2]=1.
            if partial:scale[4]=1.
            return j*scale/ALLOWANCE
        starts=(.12,.35,.65) if partial else (0.,)
        fits=[]
        for rho in starts:
            start=np.r_[np.log([.02,.5,.5,1.5]),[rho] if partial else [],.02,np.log(10.)]
            fits.append(least_squares(residual,start,jac=deriv,bounds=(lo,hi),max_nfev=180,ftol=1e-10,xtol=1e-10,gtol=1e-10))
        r=min(fits,key=lambda q:float(q.fun@q.fun));x=r.x
        if np.max(abs(residual(x)))>1:
            def excess(x):
                v=residual(x);return np.sign(v)*np.maximum(abs(v)-.0501/.051,0.)
            def excess_jac(x):return deriv(x)*(abs(residual(x))>.0501/.051)[:,None]
            feasible=least_squares(excess,x,jac=excess_jac,bounds=(lo,hi),max_nfev=160,ftol=1e-11,xtol=1e-11,gtol=1e-11)
            if np.max(abs(residual(feasible.x)))<np.max(abs(residual(x))):x=feasible.x
        p=expand(x);rr=response(array,p)-observed;j=jacobian(array,p)[:,indices]
        bound=np.zeros(7);bound[indices]=abs(np.linalg.pinv(j))@np.full(len(data),ALLOWANCE)
        candidates.append(dict(family=family,parameters=p.tolist(),linear_bounds=bound.tolist(),rank=int(np.linalg.matrix_rank(j)),parameter_count=len(indices),loss=float(rr@rr),max_absorbance_residual=float(max(abs(rr))),feasible=bool(max(abs(rr))<=ALLOWANCE+1e-12),multistart_count=len(fits)))
    good=[q for q in candidates if q['feasible']];best=min(good or candidates,key=lambda q:q['loss'])
    return {**best,'feasible_families':[q['family'] for q in good],'candidates':candidates}


def fit(data,families=('competitive','partial_competitive')):
    return copy.deepcopy(_fit(tuple(tuple(float(v) for v in row) for row in data),tuple(families)))


def propagated(s,i,t,estimate):
    return float(abs(jacobian([[1,s,i,t,0]],estimate['parameters'])[0])@estimate['linear_bounds'])
