"""Robust display-only circuit identification; no diagnosis or prediction lock."""
import numpy as np
from scipy.optimize import least_squares
from .model import response
TIMES=(0,5,15,40,120)
CYCLES=(('reference',1.5),('reference',4.5),('device',4.5))
def reference_solve(lab):
    def call(name,**args):
        first=len(lab.reference_readings());r=getattr(lab,name)(**args)
        if not r['success']:raise RuntimeError(r['message'])
        rows=lab.reference_readings()[first:] if lab.visual_only else r['observation']['readings']
        return {row['instrument']:row['value'] for row in rows}
    zeros=[call('reset_capacitor')['capacitor_v'] for _ in range(7)]
    offset=float(np.median(zeros));rows=[];device_r=None
    for path,source in CYCLES:
        call('reset_capacitor');r=call('select_resistor',selection=path)['resistance_ohm']
        if path=='device':device_r=r
        supply=call('set_source',voltage_v=source)['supply_v'];call('start_cycle',mode='charge')
        t=0
        for dt in TIMES:
            t+=dt
            for i in range(3):
                value=call('wait',seconds=dt if i==0 else 0)['capacitor_v']
                rows.append((path,r,supply,t,value-offset))
    observed=np.array([r[-1] for r in rows])
    def predict(x):
        c,g,q,contact=x[0]*.001,x[1]*1e-6,x[2]*1e-6,x[3]*1000
        return np.array([response(r+(contact if path=='device' else 0),vs,0,t,c,g,q) for path,r,vs,t,y in rows])
    fitted=least_squares(lambda x:predict(x)-observed,[1.,.1,.1,.1],bounds=([.4,0,0,0],[1.6,15,5,4]),
                         loss='soft_l1',f_scale=.0005,x_scale='jac',max_nfev=1000).x
    c,g,q,contact=map(float,[fitted[0]*1000,fitted[1],fitted[2],fitted[3]*1000])
    nominal=lab.public_setup()['nominal_device_resistance_ohm']
    fault='nonlinear_leakage' if q>.3 else 'sensor_offset' if abs(offset)>.015 else 'poor_contact' if contact>500 else 'capacitor_leakage' if g>.5 else 'resistor_drift' if abs(device_r/nominal-1)>.04 else 'capacitance_loss' if c<940 else 'none'
    if fault!='none':
        call('reset_capacitor')
        component={'nonlinear_leakage':'capacitor','capacitance_loss':'capacitor','capacitor_leakage':'capacitor','resistor_drift':'resistor','sensor_offset':'sensor','poor_contact':'contact'}[fault]
        call('replace_component',component=component)
    return lab.submit(fault,float(device_r),c,offset,contact,[g,q])
