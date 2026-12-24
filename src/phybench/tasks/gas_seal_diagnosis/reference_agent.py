"""Robust public-display strategy; visual path is a privileged CPU oracle."""
import math
import numpy as np
from scipy.optimize import least_squares
from .model import R,TEMPERATURE_K,AMBIENT_PA

def fit_exchange(rows):
    observed=np.array([r['pressure_kpa'] for r in rows])
    def predict(a):
        amount,k0,k1=a[0]*.009,a[1]*1e-10,a[2]*1e-10
        previous=0.;result=[]
        for row in rows:
            v=(row['volume_ml']+10)*1e-6
            dt=row['elapsed_s']-previous;rt=R*TEMPERATURE_K
            excess=amount*rt/v-AMBIENT_PA
            decay=math.exp(-k0*rt*dt/v)
            factor=(-math.expm1(-k0*rt*dt/v)/k0) if k0>1e-25 else rt*dt/v
            pressure=AMBIENT_PA+excess*decay/(1+k1*abs(excess)/AMBIENT_PA*factor)
            result.append(pressure/1000);amount=pressure*v/rt;previous=row['elapsed_s']
        return np.array(result)
    start=observed[0]*1000*(rows[0]['volume_ml']+10)*1e-6/(R*TEMPERATURE_K)/.009
    fitted=least_squares(lambda a:predict(a)-observed,[start,1.,2.],bounds=([.7,0.,0.],[1.3,4.,15.]),
                         loss='soft_l1',f_scale=.045,x_scale='jac',max_nfev=1500)
    return fitted.x*np.array([.009,1e-10,1e-10])

def reference_solve(lab):
    def call(name,**args):
        before=len(lab.reference_readings());response=getattr(lab,name)(**args)
        if not response['success']:raise RuntimeError(response['message'])
        rows=lab.reference_readings()[before:] if lab.visual_only else response['observation']['readings']
        return {r['instrument']:r['value'] for r in rows}
    def sample(dt=0):
        # Repeated displays are independent acquisitions, with median suppression of sparse errors.
        values=[call('wait',seconds=dt)]+[call('wait',seconds=0) for _ in range(2)]
        result=dict(values[-1]);result['pressure_kpa']=float(np.median([v['pressure_kpa'] for v in values]))
        return result
    rows=[sample()]
    for scale,steps in [(110,(0,3,5,7,10,15,20,25,30)),(150,(0,10,20,30))]:
        call('set_volume',ml=scale)
        rows.extend(sample(dt) for dt in steps)
    n,k0,k1=map(float,fit_exchange(rows))
    status='leaking' if k0>.5e-10 or k1>.5e-10 else 'sealed'
    if status=='sealed':k0=k1=0.
    if status=='leaking':
        call('replace_seal')
        def recharge():
            call('set_isolation_valve',position='open');call('set_volume',ml=190);call('set_isolation_valve',position='closed')
            call('set_volume',ml=110)
        estimates=[]
        for u in (.2,.5,.8):
            call('set_seal_compression',fraction=u);recharge()
            a=sample();b=sample(300)
            k=-(120e-6)/(R*TEMPERATURE_K*300)*math.log((b['pressure_kpa']*1000-AMBIENT_PA)/(a['pressure_kpa']*1000-AMBIENT_PA))
            estimates.append(k)
        curvature,slope,_=np.polyfit([.2,.5,.8],estimates,2)
        compression=round(float(np.clip(-slope/(2*curvature),0,1)),2)
        call('set_seal_compression',fraction=compression)
    return lab.submit(n,status,[k0,k1],'sealed')
