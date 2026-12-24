"""Robust joint fit of public tracer and reactant displays with real state resets."""
import numpy as np
from scipy.optimize import least_squares
from .model import advance
# flow, feed, speed, initial inert pulse, elapsed duration
_FIT_CACHE={}  # Indexed solely by complete public displayed data and conditions.
CONDITIONS=((.4,0.,1.,.05,4.),(.4,0.,1.,.30,4.),(.4,.4,1.,.1,4.),
            (.4,.9,1.,.1,4.),(.7,.6,.5,.1,3.),(.25,.6,2.,.1,6.),(.2,1.,2.,.3,4.))
def reference_solve(lab):
    observations=[]
    def call(name,**kw):
        before=len(lab.reference_readings());r=getattr(lab,name)(**kw)
        if not r['success']:raise RuntimeError(r['message'])
        rows=lab.reference_readings()[before:] if lab.visual_only else r['observation']['readings']
        return np.array([[v['value'] for v in rows if v['instrument']==k] for k in ('unreacted','tracer')]).T
    for flow,feed,speed,pulse,duration in CONDITIONS:
        call('drain_and_refill');call('set_flow',l_min=flow);call('set_feed',mol_l=feed);call('set_speed',factor=speed)
        call('inject_tracer',concentration_mol_l=pulse)
        observed=call('acquire',minutes=duration);extra=[call('acquire',minutes=duration) for i in range(2)]
        observations.append((dict(flow=flow,feed=feed,speed=speed,duration=duration),pulse,
                             np.concatenate([observed, *extra], axis=0)))
    scale=np.array([1.,.5,.2,3.]);target=np.concatenate([y.ravel() for c,p,y in observations])
    def residual(x):
        values=[]
        for c,pulse,y in observations:
            state=np.zeros((3,4));state[:2,3]=pulse
            duration=c['duration'];conditions={**c,'duration':3*duration}
            eff=advance(x*scale,state,**conditions,sample_times=np.arange(7)*duration/2)[2][:,[0,3]]
            values.append(eff[[0,1,2,2,3,4,4,5,6]].ravel())
        return np.concatenate(values)-target
    key=(tuple(CONDITIONS),tuple(target));cached=_FIT_CACHE.get(key)
    if cached is not None:
        x=np.array(cached)
    else:
        baseline=least_squares(lambda v:residual(np.r_[v,0.]),[1,1,1],bounds=([.1,.02,.02],[1.5,1.5,1.5]),loss='soft_l1',f_scale=.00005,x_scale='jac',max_nfev=160,diff_step=1e-4)
        if np.quantile(abs(baseline.fun),.95)<=.000085:
            x=np.r_[baseline.x,0.]*scale
        else:
            start=np.r_[baseline.x,1.]
            fit=least_squares(residual,start,bounds=([.1,.02,.02,0],[1.5,1.5,1.5,2.]),loss='soft_l1',f_scale=.00005,x_scale='jac',max_nfev=160,diff_step=1e-4)
            x=fit.x*scale
        _FIT_CACHE[key]=x.tolist()
    k,m,h,alpha=map(float,x)
    fault='concentration_dependent_circulation' if alpha>.6 else 'reagent' if k<.5 else 'mixer' if m<.2 else 'circulation' if h<.08 else 'none'
    if fault!='none':call('maintain',module='circulation' if fault.startswith('concentration') else fault)
    return lab.submit(fault,k,m,[1/h,alpha/h])
