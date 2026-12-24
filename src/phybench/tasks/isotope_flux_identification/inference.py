"""Joint isotopomer inference on supplied displays, without hidden specimen access."""
from functools import lru_cache
import copy
import numpy as np
from scipy.optimize import least_squares,minimize
from .model import predict
KEYS=('ox_flux','reverse_flux','feed_dilution','inactive_pentose')
LIMITS=np.array([.015,.06,.01,.015]);DISPLAY_BOUND=.5;FIT_BOUND=.501
LOWER=np.array([.1,0.,0.,0.]);UPPER=np.array([.8,3.,.6,.6])
NOMINAL_LOWER=np.array([.2,.04,.03,.05]);NOMINAL_UPPER=np.array([.65,.22,.15,.2])

def response(data,p):return np.concatenate([10000*predict(pattern,channel,*p) for pattern,channel,values in data])

@lru_cache(maxsize=512)
def _fit(data,nominal):
 observed=np.concatenate([v for t,c,v in data]);lo=NOMINAL_LOWER if nominal else LOWER;hi=NOMINAL_UPPER if nominal else UPPER
 initials=([.4,.12,.09,.12],) if nominal else ([.4,.12,.09,.12],[.4,1.5,.35,.35])
 def residual(x):return response(data,x)-observed
 fits=[least_squares(residual,x,bounds=(lo,hi),diff_step=1e-4,max_nfev=160,ftol=1e-10,xtol=1e-10,gtol=1e-10) for x in initials]
 fit=min(fits,key=lambda q:float(q.fun@q.fun));p=fit.x;rr=residual(p)
 if np.max(abs(rr))>FIT_BOUND:
  def excess(x):
   r=residual(x);return np.sign(r)*np.maximum(abs(r)-.50001,0.)
  feasible=least_squares(excess,p,bounds=(lo,hi),diff_step=1e-7,max_nfev=400,ftol=1e-11,xtol=1e-11,gtol=1e-11)
  if np.max(abs(residual(feasible.x)))<np.max(abs(rr)):p=feasible.x;rr=residual(p)
 # Near the half-count boundary, solve smooth two-sided inequalities directly.
 # Excess least squares can stall at a kink although a feasible vector exists.
 if FIT_BOUND<float(np.max(abs(rr)))<2:
  anchor=p.copy()
  def derivative(x):
   columns=[]
   for i in range(4):
    low=x.copy();high=x.copy();low[i]=max(lo[i],x[i]-1e-6);high[i]=min(hi[i],x[i]+1e-6)
    columns.append((residual(high)-residual(low))/(high[i]-low[i]))
   return np.column_stack(columns)
  constraints={'type':'ineq','fun':lambda x:np.r_[.50001-residual(x),.50001+residual(x)],'jac':lambda x:np.r_[-derivative(x),derivative(x)]}
  refined=minimize(lambda x:float(np.sum((x-anchor)**2)),p,jac=lambda x:2*(x-anchor),constraints=constraints,
   bounds=list(zip(lo,hi)),method='SLSQP',options={'ftol':1e-12,'maxiter':100})
  if np.max(abs(residual(refined.x)))<np.max(abs(rr)):p=refined.x;rr=residual(p)
 jac=[]
 for i in range(4):
  step=max(abs(p[i]),.1)*1e-5;low=p.copy();high=p.copy();low[i]=max(lo[i],p[i]-step);high[i]=min(hi[i],p[i]+step)
  jac.append((response(data,high)-response(data,low))/(high[i]-low[i]))
 jac=np.column_stack(jac);bound=np.sum(abs(np.linalg.pinv(jac)),axis=1)*DISPLAY_BOUND
 return dict(parameters=p.tolist(),maximum_residual_count=float(max(abs(rr))),loss=float(rr@rr),feasible=bool(max(abs(rr))<=FIT_BOUND+1e-10),
  rank=int(np.linalg.matrix_rank(jac)),linear_bounds=bound.tolist(),jacobian=jac.tolist(),multistart_count=len(fits))

def fit(data,nominal=False):return copy.deepcopy(_fit(tuple((t,c,tuple(map(float,v))) for t,c,v in data),nominal))

def propagated(pattern,channel,estimate):
 p=np.asarray(estimate['parameters']);jac=[]
 for i in range(4):
  step=max(abs(p[i]),.1)*1e-5;low=p.copy();high=p.copy();low[i]=max(LOWER[i],p[i]-step);high[i]=min(UPPER[i],p[i]+step)
  jac.append(10000*(predict(pattern,channel,*high)-predict(pattern,channel,*low))/(high[i]-low[i]))
 j=np.column_stack(jac)
 return np.sum(abs(j@np.linalg.pinv(np.asarray(estimate['jacobian']))),axis=1)*DISPLAY_BOUND
