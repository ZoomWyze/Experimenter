"""Bounded effective-model fits to public complete coupon histories only."""
from functools import lru_cache
import copy
import numpy as np
from scipy.optimize import least_squares,minimize
from .model import advance
RELATIVE=np.array([.10,.10,.15,.20,.25]);RESOLUTION=np.array([.001,.001]);FEASIBLE=.501
LOWER=np.array([1.,.1,8.,.005,.05]);UPPER=np.array([4.,.8,50.,.07,1.5])

def response(data,p):
 z=0.;coupon=None;out=[]
 for cid,packed,values,include in data:
  if cid!=coupon:z=0.;coupon=cid
  y,z=advance(p,z,**dict(packed))
  if include:out.extend(y/RESOLUTION)
 return np.asarray(out)

@lru_cache(maxsize=512)
def _fit(data,family):
 active=3 if family=='stationary' else 5;lo=LOWER[:active];hi=UPPER[:active]
 observed=np.concatenate([np.asarray(v)/RESOLUTION for cid,c,v,inc in data if inc])
 def expand(x):return np.r_[x,0.,0.] if active==3 else x
 def residual(x):return response(data,expand(x))-observed
 initials=([2.3,.35,23.],) if active==3 else (
  [2.3,.35,23.,.035,.55],[2.3,.35,23.,.015,1.1],
  [2.5,.4,18.,.04,.7],[2.,.3,25.,.03,.9])
 fits=[least_squares(residual,x,bounds=(lo,hi),max_nfev=100,diff_step=1e-5,ftol=1e-10,xtol=1e-10,gtol=1e-10) for x in initials]
 best=min(fits,key=lambda q:float(q.fun@q.fun));p=best.x;rr=residual(p)
 if max(abs(rr))>FEASIBLE and max(abs(rr))<4:
  def excess(x):
   r=residual(x);return np.sign(r)*np.maximum(abs(r)-.50001,0.)
  f=least_squares(excess,p,bounds=(lo,hi),max_nfev=160,diff_step=1e-6,ftol=1e-11,xtol=1e-11,gtol=1e-11)
  if max(abs(residual(f.x)))<max(abs(rr)):p=f.x;rr=residual(p)
 def derivative(x):
  columns=[]
  for i in range(active):
   step=max(abs(x[i]),.1)*1e-5;a=x.copy();b=x.copy();a[i]=max(lo[i],x[i]-step);b[i]=min(hi[i],x[i]+step);columns.append((residual(b)-residual(a))/(b[i]-a[i]))
  return np.column_stack(columns)
 if FEASIBLE<max(abs(rr))<1:
  anchor=p.copy();constraints={'type':'ineq','fun':lambda x:np.r_[.50001-residual(x),.50001+residual(x)],'jac':lambda x:np.r_[-derivative(x),derivative(x)]}
  f=minimize(lambda x:float(np.sum((x-anchor)**2)),p,jac=lambda x:2*(x-anchor),constraints=constraints,bounds=list(zip(lo,hi)),method='SLSQP',options={'ftol':1e-12,'maxiter':100})
  if max(abs(residual(f.x)))<max(abs(rr)):p=f.x;rr=residual(p)
 jac=derivative(p);bounds=np.sum(abs(np.linalg.pinv(jac)),axis=1)*.5
 return dict(parameters=expand(p).tolist(),maximum_residual_divisions=float(max(abs(rr))),feasible=bool(max(abs(rr))<=FEASIBLE+1e-10),rank=int(np.linalg.matrix_rank(jac)),active=active,linear_bounds=np.r_[bounds,np.zeros(5-active)].tolist(),jacobian=jac.tolist(),multistart_count=len(fits))

def fit(data,family):
 if not any(inc for c,p,v,inc in data):return dict(feasible=False,reason='no included outputs')
 frozen=tuple((cid,tuple(sorted(dict(c).items())),tuple(map(float,v)),bool(inc)) for cid,c,v,inc in data)
 return copy.deepcopy(_fit(frozen,family))

def prediction(estimate,history):
 p=np.asarray(estimate['parameters']);active=estimate['active'];data=[(1,tuple(sorted(c.items())),(),True) for c in history];expected=response(data,p)*np.tile(RESOLUTION,len(history));jac=[]
 for i in range(active):
  step=max(abs(p[i]),.1)*1e-5;a=p.copy();b=p.copy();a[i]=max(LOWER[i],p[i]-step);b[i]=min(UPPER[i],p[i]+step);jac.append((response(data,b)-response(data,a))/(b[i]-a[i]))
 j=np.column_stack(jac);bound=np.sum(abs(j@np.linalg.pinv(np.asarray(estimate['jacobian']))),axis=1)*.5*np.tile(RESOLUTION,len(history))
 return expected,bound
