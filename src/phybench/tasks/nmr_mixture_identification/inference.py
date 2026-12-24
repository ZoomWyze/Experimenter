"""Public-data spin dictionary, observation-feasible parameters and diffusion intervals."""
import itertools
from functools import lru_cache
import numpy as np
from scipy.optimize import linprog,least_squares,nnls
from .model import TREES,transfer
ENTRIES=tuple((g,e) for g in itertools.combinations(range(6),4) for e in TREES)
RESIDUAL=.100001

def canonical(c):
 g=tuple(sorted(c['windows']));e=tuple(sorted(tuple(sorted((g.index(a),g.index(b)))) for a,b in c['edges']))
 return g,e

def signal(components,settings,t1=None):
 a,t,b,d=settings;y=np.zeros(6);t1=t1 or {}
 for k,c in enumerate(components):
  g,e=canonical(c)
  if a==-1:v=np.ones(4)
  elif a in g:
   v=transfer(e,float(t),g)[:,g.index(a)].copy()
   if d>=0:
    if (k,a) not in t1:raise ValueError('unsupported recovery anchor')
    v*=1-2*np.exp(-d/t1[k,a])
  else:continue
  y[list(g)]+=1000*c['fraction']*np.exp(-b*c['diffusion'])*v
 return y

@lru_cache(maxsize=24)
def dictionary(settings):
 columns=[]
 for g,e in ENTRIES:
  column=[]
  for a,t,_,_ in settings:
   v=np.zeros(6)
   if a in g:v[list(g)]=transfer(e,float(t),g)[:,g.index(a)]
   column.extend(v)
  columns.append(column)
 return np.array(columns).T

def identify(events):
 selected=[e for e in events if e['kind']=='sample' and e['settings'][0]>=0 and e['settings'][2]==0 and e['settings'][3]==-1]
 if not selected:raise ValueError('no transfer evidence')
 A=dictionary(tuple(e['settings'] for e in selected));y=np.concatenate([e['values'] for e in selected])/1000
 coeff,_=nnls(A,y,maxiter=10000);indices=sorted(np.argsort(coeff)[-3:],key=lambda i:ENTRIES[i][0])
 return [dict(windows=list(ENTRIES[i][0]),edges=[[ENTRIES[i][0][a],ENTRIES[i][0][b]] for a,b in ENTRIES[i][1]],fraction=float(coeff[i]),diffusion=.8) for i in indices]

def unique_networks(events,components):
 selected=[e for e in events if e['kind']=='sample' and e['settings'][0]>=0 and e['settings'][2]==0 and e['settings'][3]==-1]
 if not selected:return False,[]
 settings=tuple(e['settings'] for e in selected);A=dictionary(settings);y=np.concatenate([e['values'] for e in selected])/1000;tol=RESIDUAL/1000
 sampled={a:{t for aa,t,_,_ in settings if aa==a} for a,_,_,_ in settings}
 if len(sampled)<2 or any(not any(len(sampled.get(a,set()))>=2 for a in edge) for c in components for edge in c['edges']):return False,[]
 indices=[ENTRIES.index(canonical(c)) for c in components];checks=[]
 # Minimize the attainable maximum residual in physical display units. This
 # always-feasible epigraph avoids HiGHS presolve's ambiguous infeasibility
 # status for tightly constrained, almost redundant normalized observations.
 display_A=1000*A;display_y=1000*y;n=len(ENTRIES)
 constraints=np.vstack((np.column_stack((display_A,-np.ones(len(y)))),np.column_stack((-display_A,-np.ones(len(y))))))
 objective=np.r_[np.zeros(n),1.];equality=np.r_[np.ones(n),0.][None,:]
 for index in indices:
  bounds=[(0,None)]*(n+1);bounds[index]=(0,0)
  r=linprog(objective,A_ub=constraints,b_ub=np.r_[display_y,-display_y],A_eq=equality,b_eq=[1.],bounds=bounds,method='highs',options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
  optimum=float(r.fun) if r.success else None
  checks.append(dict(excluded_index=int(index),alternative_feasible=bool(r.success and optimum<=RESIDUAL+1e-7),minimum_maximum_residual=optimum,status=int(r.status),exclusion_proven=bool(r.success and optimum>RESIDUAL+1e-7)))
 return all(r['exclusion_proven'] for r in checks),checks

def interval_fit(A,y,bounds):
 rows=[]
 for j in range(3):
  c=np.eye(3)[j];opts=[linprog(sign*c,A_ub=np.vstack((A,-A)),b_ub=np.r_[y+RESIDUAL/1000,-y+RESIDUAL/1000],bounds=bounds,method='highs') for sign in (1,-1)]
  if not all(r.success for r in opts):return None
  rows.append([float(opts[0].x[j]),float(opts[1].x[j])])
 return np.array(rows)

def diffusion_intervals(events,components):
 broad=[e for e in events if e['kind']=='sample' and e['settings'][0]==-1 and e['settings'][3]==-1]
 by={b:[e for e in broad if e['settings'][2]==b] for b in {e['settings'][2] for e in broad}}
 weights=sorted(b for b,v in by.items() if b>0 and len(v)>=2)
 if len(by.get(0,[]))<2 or len(weights)<2:return None
 incidence=np.array([[int(a in c['windows']) for c in components] for a in range(6)])
 def fit(b,bounds):
  A=np.tile(incidence,(len(by[b]),1));y=np.concatenate([e['values'] for e in by[b]])/1000
  return interval_fit(A,y,bounds)
 f=fit(0,[(.1,.6)]*3)
 if f is None:return None
 bounds=[]
 for b in weights:
  att=fit(b,[(.001,.6)]*3)
  if att is None:return None
  bounds.append(np.column_stack((-np.log(att[:,1]/f[:,0])/b,-np.log(att[:,0]/f[:,1])/b)))
 d=np.column_stack((np.max([x[:,0] for x in bounds],axis=0),np.min([x[:,1] for x in bounds],axis=0)))
 if np.any(d[:,0]>d[:,1]+1e-10):return None
 return dict(fraction=f.tolist(),diffusion=d.tolist(),positive_weights=weights,near_degenerate=bool(max(d[:,1])-min(d[:,0])<=.1+1e-10),resolved=bool(max(d[:,0])-min(d[:,1])>.1))

def fit_model(events,components,report_bounds=False):
 samples=[e for e in events if e['kind']=='sample'];cs=[dict(c) for c in components]
 if not samples:return dict(supported=False)
 groups=[canonical(c) for c in cs];keys=sorted({(k,e['settings'][0]) for e in samples if e['settings'][0]>=0 and e['settings'][3]>=0 for k,c in enumerate(cs) if e['settings'][0] in c['windows']})
 # Transfer matrices do not depend on f, D or T1. Cache this design before optimization.
 design=[]
 for e in samples:
  a,t,b,d=e['settings'];M=np.zeros((6,3))
  for k,(g,edges) in enumerate(groups):
   if a==-1:M[list(g),k]=1
   elif a in g:M[list(g),k]=transfer(edges,float(t),g)[:,g.index(a)]
  design.append((a,b,d,M))
 observed=np.array([e['values'] for e in samples]);initial=np.array([cs[0]['fraction'],cs[1]['fraction']]+[c['diffusion'] for c in cs]+[1.]*len(keys))
 low=np.array([.1,.1]+[.2]*3+[.2]*len(keys));high=np.array([.6,.6]+[1.4]*3+[3.]*len(keys))
 if report_bounds:
  for k in range(2):low[k]=max(low[k],cs[k]['fraction']-.01);high[k]=min(high[k],cs[k]['fraction']+.01)
  for k in range(3):low[k+2]=max(low[k+2],cs[k]['diffusion']-.02);high[k+2]=min(high[k+2],cs[k]['diffusion']+.02)
 f2lo=max(.1,cs[2]['fraction']-.01) if report_bounds else .1;f2hi=min(.6,cs[2]['fraction']+.01) if report_bounds else .6
 def unpack(x):return np.array([x[0],x[1],1-x[0]-x[1]]),x[2:5],dict(zip(keys,x[5:]))
 def predict(x):
  f,D,T=unpack(x);result=[]
  for a,b,d,M in design:
   w=1000*f*np.exp(-b*D)
   if a>=0 and d>=0:w=w*np.array([1-2*np.exp(-d/T[k,a]) if (k,a) in T else 1. for k in range(3)])
   result.append(M@w)
  return np.array(result)
 def residual(x):
  f,_,_=unpack(x);return np.r_[(predict(x)-observed).ravel(),max(f2lo-f[2],0)*1e6,max(f[2]-f2hi,0)*1e6]
 if np.any(low>=high):return dict(supported=False)
 x=np.clip(initial,low+1e-12,high-1e-12);r=least_squares(residual,x,bounds=(low,high),xtol=1e-12,ftol=1e-12,gtol=1e-10,max_nfev=1000)
 f,D,T=unpack(r.x);maxres=float(np.max(abs(predict(r.x)-observed)))
 fitted=[dict(c,fraction=float(f[k]),diffusion=float(D[k])) for k,c in enumerate(cs)]
 return dict(supported=bool(maxres<=RESIDUAL and f2lo-1e-8<=f[2]<=f2hi+1e-8),maximum_residual=maxres,components=fitted,t1=T)
