"""Observable history equivalence, interval witnesses and conservative baseline exclusion."""
import itertools
import numpy as np
from scipy.optimize import least_squares,minimize,linprog
from .model import predict
KEYS=('j0_per_mpa','j1_per_mpa','tau1_s','j2_per_mpa','tau2_s','fluidity_per_mpa_s')
LIMITS=dict(zip(KEYS,(.0015,.002,.25,.002,3.,.000025)))
BOUNDS=dict(zip(KEYS,((.005,.04),(.01,.08),(.5,7),(.005,.06),(8.,80.),(.00005,.001))))
ACTIVE={'single_recovery':KEYS[:3],'slow_recovery':KEYS[:5],'terminal_flow':KEYS[:3]+KEYS[5:]}

def canonical(history):
 out=[]
 for t,d in history:
  if out and abs(t-out[-1][0])<=1e-8:out[-1]=(out[-1][0],out[-1][1]+d)
  else:out.append((t,d))
 return [(t,d) for t,d in out if abs(d)>1e-12]

def same_history(a,b,check_time=True):
 x,y=canonical(a['history']),canonical(b['history'])
 return (not check_time or abs(a['time']-b['time'])<=1e-8) and len(x)==len(y) and all(abs(t-u)<=1e-8 and abs(d-e)<=1e-12 for (t,d),(u,e) in zip(x,y))

def resolve(events):
 excluded=[];conflicts=set();ok=True;groups=[]
 for e in events:
  group=next((g for g in groups if same_history(g[0],e)),None)
  if group is None:groups.append([e])
  else:group.append(e)
 for group in groups:
  if not any(abs(a['extension']-b['extension'])>.0001+1e-10 for a,b in itertools.combinations(group,2)):continue
  conflicts.update(e['event_id'] for e in group);choices=[]
  for i,e in enumerate(group):
   rest=group[:i]+group[i+1:];later=[r for r in group[i+1:] if r['specimen']!=e['specimen'] and abs(r['extension']-e['extension'])>.0001+1e-10]
   if len({r['specimen'] for r in later})>=2 and all(abs(a['extension']-b['extension'])<=.0001+1e-10 for a,b in itertools.combinations(rest,2)):choices.append(e['event_id'])
  if len(choices)==1:excluded.extend(choices)
  else:ok=False
 return [e for e in events if e['event_id'] not in excluded],conflicts,excluded,ok and len(excluded)<=1

def witness(events,kind,answer=None):
 if not events:return None
 active=ACTIVE[kind];scale=dict(zip(KEYS,(.02,.04,2.5,.025,28.,.00025)))
 if answer is not None and any(answer[k]!=0 for k in KEYS if k not in active):return None
 lo=[BOUNDS[k][0] for k in active];hi=[BOUNDS[k][1] for k in active]
 if answer is not None:
  lo=[max(v,answer[k]-LIMITS[k]) for k,v in zip(active,lo)];hi=[min(v,answer[k]+LIMITS[k]) for k,v in zip(active,hi)]
 if any(a>=b for a,b in zip(lo,hi)):return None
 s=np.array([scale[k] for k in active]);lo,hi=np.array(lo)/s,np.array(hi)/s
 def unpack(x):return {k:float(x[active.index(k)]*scale[k]) if k in active else 0. for k in KEYS}
 def residual(x):
  p=unpack(x);params=[p[k] for k in KEYS];return np.array([predict(params,e['history'],e['time'])-e['extension'] for e in events])/.00005
 start=np.array([answer[k]/scale[k] for k in active]) if answer is not None else np.ones(len(active));start=np.clip(start,lo+1e-10,hi-1e-10)
 r=least_squares(residual,start,bounds=(lo,hi),max_nfev=350,xtol=1e-12,ftol=1e-12,gtol=1e-12);x=r.x
 if max(abs(residual(x)))>1.+1e-7:
  r=minimize(lambda z:z[-1],np.r_[x,max(abs(residual(x)))],method='SLSQP',bounds=list(zip(lo,hi))+[(0,None)],constraints=[dict(type='ineq',fun=lambda z:z[-1]-np.abs(residual(z[:-1])))],options=dict(maxiter=250,ftol=1e-10));x=r.x[:-1]
 if max(abs(residual(x)))>1.+1e-7:return None
 return dict(parameters=unpack(x),maximum_extension_residual_mm=float(max(abs(residual(x)))*.00005))

def baseline_exclusion(events):
 """Prove no single-recovery model via interval-enclosed tau and linear relaxations.

 Every rejected tau interval has an infeasible LP containing all its candidates.
 Any unresolved interval conservatively prevents an exclusion claim.
 """
 if not events:return dict(excluded=False,checked_intervals=0,unresolved=True)
 if witness(events,'single_recovery') is not None:return dict(excluded=False,checked_intervals=0,unresolved=False)
 pending=[(.5,7.,0)];checked=0
 while pending and checked<4096:
  low,high,depth=pending.pop();A=[];B=[]
  for e in events:
   c0=50*sum(d for t,d in canonical(e['history']) if t<=e['time']+1e-8);lower=upper=0.
   for t,d in canonical(e['history']):
    age=e['time']-t
    if age<0:continue
    f1=-np.expm1(-age/low);f2=-np.expm1(-age/high)
    lower+=50*d*(f2 if d>=0 else f1);upper+=50*d*(f1 if d>=0 else f2)
   A.extend([[c0,lower],[-c0,-upper]]);B.extend([e['extension']+.000050000001,-e['extension']+.000050000001])
  r=linprog([0,0],A_ub=A,b_ub=B,bounds=[BOUNDS[KEYS[0]],BOUNDS[KEYS[1]]],method='highs');checked+=1
  if r.status==2:continue
  if not r.success or depth>=20:return dict(excluded=False,checked_intervals=checked,unresolved=True)
  mid=(low+high)/2;pending.extend([(low,mid,depth+1),(mid,high,depth+1)])
 return dict(excluded=not pending,checked_intervals=checked,unresolved=bool(pending))
