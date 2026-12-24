"""Fit competing constitutive models, then predict a held-out power."""
import numpy as np
from .model import profile,ROD_AREA_M2

def reference_solve(lab,alternative=False,submit=True):
    readings=[]
    def call(name,**args):
        response=getattr(lab,name)(**args)
        if not response['success']:raise RuntimeError(response['message'])
        rows=response.get('observation',{}).get('readings',[])
        if lab.visual_only:
            ids={r['reading_id'] for r in rows};rows=[r for r in lab.privileged_reference_readings() if r['reading_id'] in ids]
        readings.extend(rows);return rows
    def sample(p):
        call('set_power',power_W=p)
        def acquire():return np.array([r['value'] for r in call('wait_steady',seconds=600) if r['instrument']=='temperature_C'])
        a=acquire();b=acquire()
        if np.max(abs(a-b))>.1+1e-8:
            acquire();return acquire()
        return b
    observed=[(p,sample(p)) for p in ((6.,14.) if alternative else (5.,15.))]
    candidates=[]
    for kind in ('uniform','composite','temperature_dependent'):
        if kind=='composite':
            ks=[]
            for p,t in observed:ks.append([p*.1/(ROD_AREA_M2*(t[0]-t[2])),p*.1/(ROD_AREA_M2*(t[2]-t[4]))])
            k1,k2=np.median(ks,axis=0);params=dict(kappa_1=float(k1),kappa_2=float(k2))
        elif kind=='uniform':
            k=np.median([p*.2/(ROD_AREA_M2*(t[0]-t[4])) for p,t in observed]);params=dict(kappa=float(k))
        else:
            x=[];y=[]
            for p,t in observed:
                for pos,temp in zip((0,50,100,150),t[:4]):
                    theta=temp-20;x.append([theta,.5*theta**2]);y.append(p*(200-pos)*.001/ROD_AREA_M2)
            k,ka=np.linalg.lstsq(x,y,rcond=None)[0];params=dict(kappa=float(k),alpha=float(ka/k))
            if params['alpha']<0:params['alpha']=0.
        error=max(np.max(abs(np.array(profile(p,kind,**params))-t)) for p,t in observed)
        candidates.append((error,kind,params))
    acceptable=[c for c in candidates if c[0]<.2]
    # Prefer the simplest model when its residual is below display resolution.
    selected=next((c for c in acceptable if c[1]=='uniform'),min(candidates,key=lambda c:c[0]))
    _,kind,params=selected
    call('state_hypothesis',statement='Cross-power residuals support '+kind,prediction='Use this constitutive law at a held-out power.')
    target=9. if alternative else 10.
    call('commit_prediction',power_W=target,temperatures_C=profile(target,kind,**params))
    sample(target)
    answer=dict(model_class=kind,measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in readings],reasoning='Repeated profiles reject acquisition artifacts; competing laws are fit and tested prospectively.',**params)
    if submit:call('submit',**answer)
    return answer
