"""Exact interval feasibility for one-dimensional Fourier-law candidates."""
import itertools
import numpy as np
from scipy.optimize import linprog
from .model import ROD_AREA_M2,THERMOCOUPLE_POSITIONS_MM

def resolve(events):
 excluded=[];conflicts=set();ok=True
 def disagree(a,b):return any(abs(x-y)>.1+1e-8 for x,y in zip(a['temperatures'],b['temperatures']))
 for power in {e['power_W'] for e in events}:
  group=[e for e in events if e['power_W']==power]
  if not any(disagree(a,b) for a,b in itertools.combinations(group,2)):continue
  conflicts.update(e['event_id'] for e in group);choices=[]
  for j,old in enumerate(group):
   rest=group[:j]+group[j+1:]
   if sum(disagree(old,e) for e in group[j+1:])>=2 and all(not disagree(a,b) for a,b in itertools.combinations(rest,2)):choices.append(old['event_id'])
  if len(choices)==1:excluded.extend(choices)
  else:ok=False
 return [e for e in events if e['event_id'] not in excluded],conflicts,excluded,ok and len(excluded)<=1

def witness(events,kind,answer=None):
 if not events:return None
 def krange(key):
  return (max(20,answer[key]/1.05),min(500,answer[key]/.95)) if answer is not None else (20.,500.)
 A=[];B=[]
 if kind=='composite':
  ranges=[krange('kappa_1'),krange('kappa_2')];bounds=[(1/hi,1/lo) for lo,hi in ranges]
 elif kind=='uniform':
  lo,hi=krange('kappa');bounds=[(1/hi,1/lo)]
 else:
  lo,hi=krange('kappa');al,ah=(max(0,answer['alpha']-.002),min(.03,answer['alpha']+.002)) if answer is not None else (0.,.03)
  bounds=[(lo,hi),(0,None)];A.extend([[al,-1],[-ah,1]]);B.extend([0.,0.])
 if any(lo>hi for lo,hi in (ranges if kind=='composite' else [(lo,hi)])):return None
 for e in events:
  p=e['power_W']
  for x,temp in zip(THERMOCOUPLE_POSITIONS_MM,e['temperatures']):
   d=(200-x)*.001;lower=temp-20-.050000001;upper=temp-20+.050000001;Q=p*d/ROD_AREA_M2
   if kind=='temperature_dependent':
    A.extend([[lower,.5*lower**2],[-upper,-.5*upper**2]]);B.extend([Q,-Q])
   else:
    row=[p*max(0,d-.1)/ROD_AREA_M2,p*min(d,.1)/ROD_AREA_M2] if kind=='composite' else [Q]
    A.extend([row,[-x for x in row]]);B.extend([upper,-lower])
 try:r=linprog(np.zeros(len(bounds)),A_ub=A,b_ub=B,bounds=bounds,method='highs')
 except ValueError:return None
 if not r.success:return None
 if kind=='composite':return dict(kappa_1=1/float(r.x[0]),kappa_2=1/float(r.x[1]))
 if kind=='uniform':return dict(kappa=1/float(r.x[0]))
 return dict(kappa=float(r.x[0]),alpha=float(r.x[1]/r.x[0]))

def baseline_exclusion(events,kind):
 if kind=='uniform':return True,[]
 powers=sorted({e['power_W'] for e in events if witness([e],'uniform') is None})
 return len(powers)>=2,powers
