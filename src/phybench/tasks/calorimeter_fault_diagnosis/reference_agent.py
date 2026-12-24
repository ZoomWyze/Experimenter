"""Robust inference from instrument displays; all notes and validation are optional."""
import numpy as np
from scipy.optimize import least_squares
from .model import advance,WATER_C
MASSES=(50.,100.)
HEAT_TIMES=(30,90,180,300)
COOL_TIMES=(30,90,180)
BATH_TIMES=(2,6,12,30)
SOLID_TIMES=(3,6,12,24)
REPEATS=3

def reference_solve(lab):
    def call(name,**kwargs):
        before=len(lab.reference_readings());reply=getattr(lab,name)(**kwargs)
        if not reply['success']:raise RuntimeError(reply['message'])
        rows=lab.reference_readings()[before:] if lab.visual_only else reply['observation']['readings']
        return {r['instrument']:r['value'] for r in rows}
    def points(times):
        rows=[];previous=0
        for t in times:
            for i in range(REPEATS):rows.append((t,call('wait',seconds=t-previous if i==0 else 0)['temperature']))
            previous=t
        return rows
    call('reference_bath');bath=points(BATH_TIMES)
    conditions=[]
    for mass in MASSES:
        call('fill_water',mass_g=mass);call('set_heater',power_w=20)
        heat=points(HEAT_TIMES);call('set_heater',power_w=0);cool=points(COOL_TIMES)
        conditions.append((mass,heat,cool))
    observed=np.array([v for _,v in bath]+[v for _,heat,cool in conditions for t,v in heat+cool])
    def predict(x):
        cup,loss,q,tau=x[0]*20,x[1]*.1,x[2]*.02,x[3]*10
        values=[40-20*np.exp(-t/tau) for t,v in bath]
        for mass,heat,cool in conditions:
            capacity=mass*WATER_C+cup
            values.extend(advance(20,20,t,capacity,loss,tau,20,q)[1] for t,v in heat)
            end=advance(20,20,HEAT_TIMES[-1],capacity,loss,tau,20,q)
            values.extend(advance(*end,t,capacity,loss,tau,0,q)[1] for t,v in cool)
        return np.array(values)
    initial_tau=float(np.median([-t/np.log(max(1e-9,(40-v)/20)) for t,v in bath if v<39.9]))
    x=least_squares(lambda x:predict(x)-observed,[1.,1.,.1,initial_tau/10],bounds=([.25,.1,0.,.1],[3.,8.,2.,4.5]),
                    loss='soft_l1',f_scale=.01,x_scale='jac',max_nfev=1000).x
    cup,loss,q,tau=map(float,[x[0]*20,x[1]*.1,x[2]*.02,x[3]*10])
    diagnosis='nonlinear_insulation' if q>.004 else 'probe' if tau>8 else 'insulation' if loss>.25 else 'none'
    final_loss,final_q,final_tau=loss,q,tau
    if diagnosis!='none':
        component='insulation' if diagnosis=='nonlinear_insulation' else diagnosis
        call('replace_component',component=component)
        if component=='insulation':final_loss,final_q=.08,0.
        else:final_tau=3.
    call('fill_water',mass_g=50);call('add_solid',mass_g=50,temperature_c=60)
    solid=points(SOLID_TIMES);ys=np.array([v for t,v in solid])
    def solid_predict(x):
        specific=x[0]*900;capacity=50*WATER_C+cup;amount=.05*specific
        mixed=(20*capacity+60*amount)/(capacity+amount)
        return np.array([advance(mixed,20,t,capacity+amount,final_loss,final_tau,0,final_q)[1] for t,v in solid])
    cs=float(least_squares(lambda x:solid_predict(x)-ys,[1.],bounds=([.4],[1.8]),loss='soft_l1',f_scale=.01).x[0]*900)
    return lab.submit(cup,tau,diagnosis,cs,[loss,q])
