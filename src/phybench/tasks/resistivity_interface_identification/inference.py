"""Display-only polarity, spatial-symmetry certificates and feasible numerical witnesses."""
import itertools
from functools import lru_cache
import numpy as np
from scipy.optimize import least_squares,linprog
from .physics import resistance
KEYS=('center','spacing','current')

def same(a,b):return all(a[k]==b[k] for k in KEYS)

def resolve(events):
    excluded=[];conflicts=set();ok=True
    for setting in {tuple(e[k] for k in KEYS) for e in events}:
        group=[e for e in events if tuple(e[k] for k in KEYS)==setting]
        if not any(abs(a['voltage']-b['voltage'])>.002+1e-10 for a,b in itertools.combinations(group,2)):continue
        conflicts.update(e['event_id'] for e in group);candidates=[]
        for j,old in enumerate(group):
            rest=[e for e in group if e is not old]
            later=[e for e in group[j+1:] if abs(e['voltage']-old['voltage'])>.002+1e-10]
            if len(later)>=2 and all(abs(a['voltage']-b['voltage'])<=.001+1e-10 for a,b in itertools.combinations(rest,2)):candidates.append(old['event_id'])
        if len(candidates)!=1:ok=False
        else:excluded.extend(candidates)
    return [e for e in events if e['event_id'] not in excluded],conflicts,excluded,ok and len(excluded)<=1

def offset_interval(events):
    means=[]
    for a,b in itertools.combinations(events,2):
        if a['center']==b['center'] and a['spacing']==b['spacing'] and abs(a['current']+b['current'])<1e-9:
            means.append((a['voltage']+b['voltage'])/2)
    if not means:return None
    lo=max(means)-.0005000001;hi=min(means)+.0005000001
    return (lo,hi) if lo<=hi else None

def design(events,first):
    geometry={(e['center'],e['spacing']) for e in events};spacing={s for c,s in geometry}
    shifted=sum(any(c1<0<c2 and c2-c1>=6 and (c1,s) in geometry and (c2,s) in geometry for c1,_ in geometry for c2,_ in geometry) for s in spacing)
    repeat=first is not None and any(e['event_id']==first['event_id'] for e in events) and any(e['event_id']!=first['event_id'] and same(e,first) for e in events)
    return bool(len(geometry)>=8 and len(spacing)>=4 and min(spacing)<=2 and max(spacing)>=10 and shifted>=2 and offset_interval(resolve(events)[0]) is not None and repeat)

def mirror_witness(events,dip):
    evidence=[]
    for a,b in itertools.combinations(events,2):
        left,right=(a,b) if a['center']<b['center'] else (b,a)
        if left['center']>-3 or left['center']!=-right['center'] or left['spacing']!=right['spacing'] or left['current']!=right['current']:continue
        delta=(right['voltage']-left['voltage'])/right['current']
        if abs(right['voltage']-left['voltage'])>.002+1e-10 and delta*dip>0:evidence.append(dict(spacing=left['spacing'],event_ids=[left['event_id'],right['event_id']],transfer_difference=delta))
    return evidence if len({e['spacing'] for e in evidence})>=2 else []

@lru_cache(maxsize=256)
def witness(data,lower,upper,initial):
    """A positive result is an explicit common candidate, never a uniqueness claim."""
    c,s,i,v=np.asarray(data,dtype=float).T;lo=np.array(lower);hi=np.array(upper)
    if np.any(lo>hi):return None
    fixed=np.isclose(lo,hi,atol=1e-12,rtol=0);free=np.where(~fixed)[0];center=np.clip(np.asarray(initial,dtype=float),lo,hi)
    def unpack(x):
        p=center.copy();p[free]=x;return p
    cache={}
    def residual(x):
        p=unpack(x);key=tuple(p[:4])
        if key not in cache:cache[key]=np.array([resistance(cc,ss,*p[:4]) for cc,ss in zip(c,s)])
        return i*cache[key]+p[4]-v
    first_error=residual(center[free])
    if np.max(abs(first_error))<=.001+1e-9:
        return dict(parameters=list(map(float,center)),maximum_voltage_residual_mv=float(np.max(abs(first_error))),limitation='bounded feasible witness, not global uniqueness')
    if not len(free):candidate=center
    else:
        fit=least_squares(residual,center[free],bounds=(lo[free],hi[free]),diff_step=1e-4,xtol=1e-8,ftol=1e-8,gtol=1e-9,max_nfev=45,x_scale='jac')
        candidate=unpack(fit.x)
    error=i*np.array([resistance(cc,ss,*candidate[:4]) for cc,ss in zip(c,s)])+candidate[4]-v
    if np.max(abs(error))>.001+1e-9:return None
    return dict(parameters=list(map(float,candidate)),maximum_voltage_residual_mv=float(np.max(abs(error))),limitation='bounded local search positive feasible witness, not global uniqueness')

def support(events,answer):
    offset=offset_interval(events)
    if not events or offset is None:return None
    values=[answer[k] for k in ('rho_upper','rho_lower','depth_m','dip_deg','offset_mv')]
    lower=[max(40,values[0]/1.08),max(10,values[1]/1.08),max(2,values[2]/1.08),max(-18,values[3]-2),max(-2,values[4]-.015,offset[0])]
    upper=[min(200,values[0]/.92),min(100,values[1]/.92),min(7,values[2]/.92),min(18,values[3]+2),min(2,values[4]+.015,offset[1])]
    if answer['model_class']=='horizontal':lower[3]=upper[3]=0.
    return witness(tuple(tuple(e[k] for k in ('center','spacing','current','voltage')) for e in events),tuple(lower),tuple(upper),tuple(values))
