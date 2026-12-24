"""Conservative analytic relay envelopes from submitted parameters and controls."""
from functools import lru_cache
from itertools import product
import numpy as np
from .model import MU0


@lru_cache(maxsize=256)
def envelopes(controls,parameters):
    up,down,w,tau=parameters
    variants=list(product((-55.,55.),(-55.,55.)))
    ups=np.array([[value+a for a,b in variants] for value in up])
    downs=np.array([[value+b for a,b in variants] for value in down])
    taus=(tau/1.1,tau/.9) if tau else (0.,0.)
    states=-np.ones_like(ups);polarization_lo=-np.ones_like(ups);polarization_hi=-np.ones_like(ups)
    weights=np.array([w/1.02,w/.98])
    sample_h=-1800.;result=[]
    def relax(low,high,state,dt):
        factors=[np.exp(-np.asarray(dt)/t) if t else np.zeros_like(np.asarray(dt)) for t in taus]
        candidates=np.stack([state+(p-state)*factor for p in (low,high) for factor in factors])
        return candidates.min(axis=0),candidates.max(axis=0)
    for kind,start,target,duration,points in controls:
        if kind=='reference':
            hs=np.linspace(start,target,points)
            result.append((MU0*hs,MU0*hs))
            continue
        lows=[];highs=[]
        initial=sample_h
        for index in range(points):
            h=initial+(target-initial)*index/(points-1)
            dt=duration/(points-1) if index else 0.
            if h>sample_h:
                crossing=(sample_h<ups)&(ups<=h)&(states<0)
                when=np.clip((ups-sample_h)/(h-sample_h)*dt,0.,dt)
                new=np.where(crossing,1.,states)
            elif h<sample_h:
                crossing=(h<=downs)&(downs<sample_h)&(states>0)
                when=np.clip((downs-sample_h)/(h-sample_h)*dt,0.,dt)
                new=np.where(crossing,-1.,states)
            else:
                crossing=np.zeros_like(states,dtype=bool);when=np.zeros_like(states);new=states
            before_lo,before_hi=relax(polarization_lo,polarization_hi,states,when)
            switched_lo,switched_hi=relax(before_lo,before_hi,new,dt-when)
            ordinary_lo,ordinary_hi=relax(polarization_lo,polarization_hi,states,dt)
            polarization_lo=np.where(crossing,switched_lo,ordinary_lo)
            polarization_hi=np.where(crossing,switched_hi,ordinary_hi)
            states=new;sample_h=h
            possible=np.stack((polarization_lo,polarization_hi))[:,:,:,None]*weights[None,None,None,:]
            lows.append(float(possible.min(axis=(0,2,3)).sum()+MU0*h))
            highs.append(float(possible.max(axis=(0,2,3)).sum()+MU0*h))
        result.append((np.asarray(lows),np.asarray(highs)))
    return result


def bounds(events,answer):
    controls=tuple((e['kind'],e['start'],e['target'],e['duration'],e['points']) for e in events)
    parameters=(tuple(answer['up_fields']),tuple(answer['down_fields']),answer['component_t'],answer['tau_s'])
    return envelopes(controls,parameters)


def assess_points(events,rows,matched,answer,excluded=()):
    envelope=bounds(events,answer);bad=[];count=0
    margin=.00005+MU0*.5+1e-12
    for e,(low,high) in zip(events,envelope):
        for i in range(e['points']):
            h,b=e['reading_ids'][2*i:2*i+2]
            if {h,b}<=matched and b not in excluded:
                count+=1;value=rows[b]['value']
                if not low[i]-margin<=value<=high[i]+margin:bad.append(b)
    return dict(passed=bool(count and not bad),points=count,inconsistent_ids=bad,
                limitation='independent corner envelopes are conservative necessary model support, not a globally unique parameter fit')
