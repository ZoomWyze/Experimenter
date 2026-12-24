"""Finite public-domain indexing and joint display-feasibility refinement."""
from functools import lru_cache
import itertools
import numpy as np
from scipy.optimize import least_squares
from .model import spectrum
TOL=.010001

def observations(events):return tuple((e['wavelength'],e['start'],e['stop'],.06 if e['mode']=='fine' else .35,tuple(e['values'])) for e in events if e['sample']=='unknown' and e['values'])

def zero_interval(events):
 intervals=[];certified_scan=False
 for e in events:
  if e['sample']!='standard' or e['wavelength']!=.15406:continue
  certified_scan=certified_scan or len(e['values'])>=2
  for value in e['values']:
   certified=min((28.44,47.30,56.12),key=lambda x:abs(x-value));z=value-certified
   if abs(z)>.5:return None
   intervals.append((z-.0050001,z+.0050001))
 if not intervals or not certified_scan:return None
 lo=max(z[0] for z in intervals);hi=min(z[1] for z in intervals)
 return (lo,hi) if lo<=hi else None

def expected(x,cubic,center,obs):
 a=float(x[0]);c=a if cubic else float(x[1]);z=float(x[-1])
 return [spectrum(a,c,center,w,lo,hi,res,z) for w,lo,hi,res,values in obs]

def quality(x,cubic,center,obs):
 total=0.
 for e,(_,_,_,_,v) in zip(expected(x,cubic,center,obs),obs):
  if not len(e) or not len(v):return 1e6
  dist=abs(np.array(v)[:,None]-e);total+=float(np.mean(dist.min(axis=0)**2)+np.mean(dist.min(axis=1)**2))+abs(len(e)-len(v))*.1
 return total

def refine(x,cubic,center,obs,zrange,report=None):
 low=[.35]+([] if cubic else [.3325])+[zrange[0]];high=[.46]+([] if cubic else [.5152])+[zrange[1]]
 if report:
  low[0]=max(low[0],report['a_nm']/1.005);high[0]=min(high[0],report['a_nm']/.995)
  if cubic:low[0]=max(low[0],report['c_nm']/1.005);high[0]=min(high[0],report['c_nm']/.995)
  else:low[1]=max(low[1],report['c_nm']/1.005);high[1]=min(high[1],report['c_nm']/.995)
  low[-1]=max(low[-1],report['zero_deg']-.02);high[-1]=min(high[-1],report['zero_deg']+.02)
 if any(a>=b for a,b in zip(low,high)):return None
 def residual(y):
  out=[]
  for e,(_,_,_,_,v) in zip(expected(y,cubic,center,obs),obs):
   if not len(e):out.extend([20.]*len(v));out.append(20.);continue
   vv=np.array(v);out.extend(vv-e[abs(vv[:,None]-e).argmin(axis=1)]);out.append(float(len(e)-len(v)))
  if not cubic:out.extend((max(.95-y[1]/y[0],0)*100,max(y[1]/y[0]-1.12,0)*100))
  return np.array(out)
 fit=least_squares(residual,np.clip(x,np.array(low)+1e-12,np.array(high)-1e-12),bounds=(low,high),diff_step=1e-5,max_nfev=90,xtol=1e-11,ftol=1e-11,gtol=1e-10)
 y=fit.x;a=float(y[0]);c=a if cubic else float(y[1]);es=expected(y,cubic,center,obs);same=all(len(e)==len(o[-1]) for e,o in zip(es,obs));error=max((float(max(abs(e-np.array(o[-1])))) for e,o in zip(es,obs) if len(e)==len(o[-1]) and len(e)),default=1e6)
 return dict(a_nm=a,c_nm=c,zero_deg=float(y[-1]),centering=center,symmetry='cubic' if cubic else 'tetragonal',maximum_residual=error,peak_counts_match=same,supported=bool(same and error<=TOL and .95-1e-10<=c/a<=1.12+1e-10),quality=quality(y,cubic,center,obs))

@lru_cache(maxsize=256)
def candidates(obs,zrange):
 if not obs:return ()
 w,lo,hi,res,values=next((o for o in obs if len(o[-1])>=2),obs[0]);z=sum(zrange)/2;d2=(2*np.sin(np.radians((np.array(values[:2])-z)/2))/w)**2
 results=[]
 for center in ('P','I'):
  seeds=[]
  for n in range(1,76):
   a=float(np.sqrt(n/d2[0]))
   if .35<=a<=.46:seeds.append([a,z])
  seeds+= [[a,z] for a in np.linspace(.35,.46,18)]
  for x in sorted(seeds,key=lambda x:quality(x,True,center,obs))[:5]:
   r=refine(x,True,center,obs,zrange)
   if r:results.append(r)
  seeds=[]
  indices=list({(h*h+k*k,l*l) for h,k,l in itertools.product(range(4),repeat=3) if h+k+l and (center=='P' or (h+k+l)%2==0)})
  if len(d2)>=2:
   for i,j in itertools.product(indices,repeat=2):
    matrix=np.array([i,j],float)
    if abs(np.linalg.det(matrix))<.1:continue
    u,v=np.linalg.solve(matrix,d2)
    if min(u,v)<=0:continue
    a,c=1/np.sqrt(u),1/np.sqrt(v)
    if .35<=a<=.46 and .95<=c/a<=1.12:seeds.append([a,c,z])
  for x in sorted(seeds,key=lambda x:quality(x,False,center,obs))[:8]:
   r=refine(x,False,center,obs,zrange)
   if r:results.append(r)
 return tuple(results)

def assess_model(events,claim=None):
 zr=zero_interval(events);obs=observations(events)
 if zr is None or not obs:return dict(supported=False,reason='missing calibration or unknown peaks')
 fits=list(candidates(obs,zr));viable=[r for r in fits if r['supported']];preferred=[r for r in viable if r['symmetry']=='cubic'] or viable
 if not preferred:return dict(supported=False,reason='no feasible enumerated lattice',fits=fits)
 best=min(preferred,key=lambda r:r['maximum_residual']);other={r['centering'] for r in viable if r['centering']!=best['centering']};branch=not other
 if claim:
  chosen=[r for r in fits if r['centering']==claim['centering'] and r['symmetry']==claim['symmetry']]
  supported=[]
  for r in sorted(chosen,key=lambda r:r['quality'])[:3]:
   cubic=claim['symmetry']=='cubic';x=[r['a_nm']]+([] if cubic else [r['c_nm']])+[r['zero_deg']];rr=refine(x,cubic,claim['centering'],obs,zr,claim)
   if rr and rr['supported']:supported.append(rr)
  matching=best['centering']==claim['centering'] and best['symmetry']==claim['symmetry'];branch=branch and matching and bool(supported)
  if supported:best=min(supported,key=lambda r:r['maximum_residual'])
 rejected_windows=[]
 if best['symmetry']=='tetragonal':
  windows={o[:4] for o in obs if o[3]==.06}
  for window in windows:
   subset=tuple(o for o in obs if o[:4]==window)
   local=list(candidates(subset,zr));cubic=[r for r in local if r['symmetry']=='cubic' and r['supported']]
   if not cubic:rejected_windows.append(list(window))
  branch=branch and len({tuple(w[1:3]) for w in rejected_windows})>=2
 return dict(supported=bool(branch),best=best,viable_families=sorted({r['centering']+'-'+r['symmetry'] for r in viable}),cubic_rejected_windows=rejected_windows,zero_interval=list(zr),scope='finite low-index candidate enumeration and bounded local refinement, not global uniqueness proof')
