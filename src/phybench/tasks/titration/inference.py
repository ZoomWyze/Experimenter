"""Charge-balance interval witnesses from received burette and pH displays."""
import numpy as np
from scipy.optimize import least_squares,linprog,minimize

def unpack(kind,x):
 c=float(x[0])/1000
 if kind=='strong_monoprotic':return dict(acid_concentration_M=c,second_component_concentration_M=None,pka_values=[],equivalence_volumes_ml=[250*c])
 if kind=='weak_monoprotic':return dict(acid_concentration_M=c,second_component_concentration_M=None,pka_values=[float(x[1])],equivalence_volumes_ml=[250*c])
 if kind=='diprotic':return dict(acid_concentration_M=c,second_component_concentration_M=None,pka_values=[float(x[1]),float(x[2])],equivalence_volumes_ml=[250*c,500*c])
 d=float(x[1])/1000
 return dict(acid_concentration_M=c,second_component_concentration_M=d,pka_values=[float(x[2])],equivalence_volumes_ml=[250*c,250*(c+d)])

def fit(rows,kind,answer=None):
 if not rows:return None,[]
 volumes=np.array([r['volume'] for r in rows]);ph=np.array([r['ph'] for r in rows]);hl=10**(-(ph-.05));hh=10**(-(ph+.05))
 rlo=((hl-1e-14/hl)*(75+volumes+.01)+.1*(volumes+.01))/25
 rhi=((hh-1e-14/hh)*(75+np.maximum(0,volumes-.01))+.1*np.maximum(0,volumes-.01))/25
 scale=np.maximum(rlo-rhi,1e-6)
 def charge(h,x):
  if kind=='strong_monoprotic':return np.full_like(h,x[0]/1000)
  if kind=='weak_monoprotic':
   ka=10**(-x[1]);return x[0]/1000*ka/(h+ka)
  if kind=='diprotic':
   a,b=10**(-x[1]),10**(-x[2]);return x[0]/1000*(a*h+2*a*b)/(h*h+a*h+a*b)
  ka=10**(-x[2]);return x[0]/1000+x[1]/1000*ka/(h+ka)
 n={'strong_monoprotic':1,'weak_monoprotic':2,'diprotic':3,'strong_weak_mixture':3}[kind]
 lo=[1.]+([1.] if kind=='strong_weak_mixture' else [])+[1.]*(n-(2 if kind=='strong_weak_mixture' else 1));hi=[200.]+([200.] if kind=='strong_weak_mixture' else [])+[12.]*(n-(2 if kind=='strong_weak_mixture' else 1))
 start=[100.] if kind=='strong_monoprotic' else ([100.,4.7] if kind=='weak_monoprotic' else ([65.,2.7,7.3] if kind=='diprotic' else [40.,40.,7.]))
 if answer is not None:
  start=[answer['acid_concentration_M']*1000]+([answer['second_component_concentration_M']*1000] if kind=='strong_weak_mixture' else [])+answer['pka_values']
  for i,x in enumerate(start):
   if i==0 or (kind=='strong_weak_mixture' and i==1):
    tol=.04 if i==1 else .02;lo[i]=max(lo[i],x/(1+tol));hi[i]=min(hi[i],x/(1-tol))
   else:
    tol=.30 if kind=='diprotic' and i==1 else .15;lo[i]=max(lo[i],x-tol);hi[i]=min(hi[i],x+tol)
 if any(a>=b for a,b in zip(lo,hi)):return None,[]
 def gaps(x):
  g=list((charge(hl,x)-rlo)/scale)+list((rhi-charge(hh,x))/scale)
  if kind=='diprotic':g.append(x[1]-x[2])
  if answer is not None:
   for v,t in zip(unpack(kind,x)['equivalence_volumes_ml'],answer['equivalence_volumes_ml']):g.extend([(v-t-.25)/.25,(t-v-.25)/.25])
  return np.array(g)
 if kind=='strong_monoprotic':
  lower=max(lo[0],float(np.max(rhi))*1000);upper=min(hi[0],float(np.min(rlo))*1000)
  if answer is not None:
   t=answer['equivalence_volumes_ml'][0];lower=max(lower,(t-.25)*4);upper=min(upper,(t+.25)*4)
  x=np.array([np.clip(start[0],min(lower,upper),max(lower,upper))]);ok=lower<=upper+1e-8
 else:
  start=np.clip(start,np.array(lo)+1e-9,np.array(hi)-1e-9)
  r=least_squares(lambda x:np.maximum(gaps(x),0),start,bounds=(lo,hi),max_nfev=250,ftol=1e-11,xtol=1e-11,gtol=1e-11);x=r.x;ok=np.max(gaps(x))<=1e-5
  if not ok:
   r=minimize(lambda z:z[-1],np.r_[x,max(0,np.max(gaps(x)))],method='SLSQP',bounds=list(zip(lo,hi))+[(0,None)],constraints=[dict(type='ineq',fun=lambda z:z[-1]-gaps(z[:-1]))],options=dict(maxiter=150,ftol=1e-10));x=r.x[:-1];ok=np.max(gaps(x))<=1e-5
 witness=unpack(kind,x) if ok else None
 return witness,np.maximum(gaps(x)[:len(rows)],gaps(x)[len(rows):2*len(rows)]).tolist()

def witness(rows,kind,answer=None):return fit(rows,kind,answer)[0]

def cover(rows,endpoints,window=.6,dense=True,overshoot=True):
 if not rows:return False
 v=[r['volume'] for r in rows]
 return all(any(e-window<=x<e for x in v) and any(e<x<=e+window for x in v) and (not dense or sum(abs(x-e)<=window for x in v)>=3) for e in endpoints) and (not overshoot or max(v)>=endpoints[-1]+1.5)

def resolve(rows,kind,answer):
 w,gaps=fit(rows,kind,answer)
 if w:return rows,None,w
 # Only a later independently resolved aliquot can justify removing one display.
 for i in sorted(range(len(rows)),key=lambda i:gaps[i] if gaps else 0,reverse=True):
  old=rows[i];remaining=rows[:i]+rows[i+1:];candidate=witness(remaining,kind,answer)
  if not candidate:continue
  endpoints=candidate['equivalence_volumes_ml']
  for sid in sorted({r['sample_id'] for r in remaining if r['sample_id']>old['sample_id']}):
   controls=[r for r in remaining if r['sample_id']==sid]
   if cover(controls,endpoints) and any(abs(r['volume']-old['volume'])<=2.5 for r in controls):return remaining,old,candidate
 return rows,None,None
