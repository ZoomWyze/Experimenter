"""Public-operation, display-only inverse reference; no access to hidden parameters."""
from functools import lru_cache
import numpy as np
from scipy.optimize import least_squares
from .model import advance
from .contract import HOLDOUT
@lru_cache(maxsize=128)
def identify(records):
    def residual(x,history):
        p=list(x) if history else list(x)+[0.,0.];z=0.;out=[]
        for packed,fresh,values in records:
            if fresh:z=0.
            y,z=advance(p,z,**dict(packed));out.extend((y-np.array(values))/[.003,.001])
        return out
    one=least_squares(residual,[2.3,.35,23],args=(False,),bounds=([1,.1,8],[4,.8,50]),
                      loss='soft_l1',f_scale=1.,max_nfev=80)
    # A single contaminated displayed row should not force the stationary
    # reference onto the history-dependent boundary.
    if np.median(abs(np.array(one.fun)))<.5:return tuple(one.x)+(0.,0.)
    starts=([2.3,.35,23,.035,.55],[2.3,.35,23,.02,.4],[2.5,.4,18.,.04,.7])
    fits=[least_squares(residual,start,args=(True,),bounds=([1,.1,8,.005,.05],[4,.8,50,.07,1.5]),
                        loss='soft_l1',f_scale=1.,max_nfev=160,diff_step=1e-4)
          for start in starts]
    return tuple(min(fits,key=lambda candidate:float(candidate.fun@candidate.fun)).x)
def solve(lab,alternative=False):
    rows=[];records=[]
    current_pressure=lab.pressure;current_crossflow=lab.crossflow
    def call(name,**kw):
        n=len(lab.reference_readings()) if lab.visual_only else 0
        r=getattr(lab,name)(**kw)
        if not r['success']:raise RuntimeError(name+': '+r['message'])
        rr=lab.reference_readings()[n:] if lab.visual_only else r['observation']['readings']
        rows.extend({k:v[k] for k in ('reading_id','instrument','value','unit')} for v in rr)
        return [v['value'] for v in rr]
    def run(c,fresh=True,record=True):
        nonlocal current_pressure,current_crossflow
        if fresh:call('install_coupon')
        call('load_feed',concentration=c['feed'])
        if c['pressure']!=current_pressure:
            call('set_pressure',pressure=c['pressure']);current_pressure=c['pressure']
        if c['crossflow']!=current_crossflow:
            call('set_crossflow',crossflow=c['crossflow']);current_crossflow=c['crossflow']
        v=call('acquire',duration=c['duration'])
        if record:records.append((tuple(sorted(c.items())),fresh,(v[4],v[3])))

    base=dict(pressure=13. if alternative else 12.,crossflow=.12 if alternative else .1,feed=38. if alternative else 40.,duration=.5)
    run(base);run(base);run(base)
    median=tuple(np.median([r[2] for r in records],axis=0))
    records[:3]=[(r[0],True,median) for r in records[:3]]
    run(dict(base,crossflow=.27 if alternative else .25));run(dict(base,feed=0.,pressure=6.))
    run(dict(base,pressure=8.));run(dict(base,pressure=18.,duration=.2),False)
    run(dict(base,pressure=18.,duration=1.),False);run(dict(base,pressure=8.),False)
    run(dict(base,pressure=6.,duration=.4));run(dict(base,pressure=16. if alternative else 19.,duration=.3),False);run(dict(base,pressure=6.,duration=.6),False)
    history_conditions=[dict(base,pressure=4.,crossflow=.2,feed=50.,duration=.5),
                        dict(base,pressure=20.,crossflow=.2,feed=50.,duration=.5),
                        dict(base,pressure=4.,crossflow=.2,feed=50.,duration=.5),
                        dict(base,pressure=20.,crossflow=.2,feed=50.,duration=.5)]
    for index,condition in enumerate(history_conditions):run(condition,fresh=index==0)
    reverse_history=[dict(base,pressure=20.,crossflow=.05,feed=50.,duration=.5),
                     dict(base,pressure=8.,crossflow=.05,feed=0.,duration=.5),
                     dict(base,pressure=20.,crossflow=.05,feed=50.,duration=.5)]
    for index,condition in enumerate(reverse_history):run(condition,fresh=index==0)
    p=list(identify(tuple(records)));z=0.;pred=[]
    validation=[dict(pressure=10.,crossflow=.19,feed=32.,duration=.8),dict(pressure=16.,crossflow=.13,feed=32.,duration=1.2)] if alternative else HOLDOUT
    for c in validation:
        y,z=advance(p,z,**c);pred.extend(y.tolist())
    call('commit_prediction',mechanism='history_dependent' if p[3] else 'stationary',parameters=p,predictions=pred,validation_conditions=validation)
    run(validation[0],record=False);run(validation[1],fresh=False,record=False)
    answer=dict(measurements=rows,reasoning='Joint water/salt contrasts and two independent full pressure histories support prospective two-window validation.')
    result=lab.submit(**answer)
    if not result['success']:raise RuntimeError(result['message'])
    return answer
