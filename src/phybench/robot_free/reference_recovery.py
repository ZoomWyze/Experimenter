"""Additional display-only fits and reliability residuals for current references."""
import math
import numpy as np
from scipy.optimize import least_squares


def circuit_fit(lab,a):
    e0=float(a['emf_v']);r0=float(a['internal_resistance_ohm']);k0=float(a['polarization_ohm_per_a'])
    for load in np.linspace(2.3,8.7,12):
        lab.set_rheostat(float(load));lab.close_switch();lab.open_switch()
    from phybench.tasks.circuit.evidence import fit_response
    clean=[row for row in lab.readings if (not row['closed']) or abs(row['voltage_v']-(e0-r0*row['current_a']-k0*row['current_a']**2))<=0.08]
    p=fit_response(clean if len(clean)>=4 else lab.readings,curved=k0>1.5)
    return map(float,p)


def oscillator_fit(lab,a):
    center=a['natural_frequency_hz']
    for f in np.unique(np.clip(np.round(np.linspace(center-.35,center+.35,11),2),2,5)):
        lab.set_drive_frequency(float(f))
        for _ in range(3):
            response = lab.drive_sample()
            if not response['success']:
                raise RuntimeError(response['message'])
    groups={}
    for event in lab.events:
        if event['kind']!='drive':continue
        rr={r['instrument']:r['value'] for r in lab._displayed if r['reading_id'] in event['reading_ids']}
        groups.setdefault((rr['frequency_hz'],rr['drive_amplitude_mm']),[]).append(
            [rr['response_amplitude_mm'],rr['phase_deg']])
    controls=np.array(list(groups));values=np.array([np.median(v,axis=0) for v in groups.values()])
    values[:,0]=[min(row[0] for row in group) for group in groups.values()]
    def residual(p):
        ratio=controls[:,0]/p[0];z=1/(1-ratio**2+2j*p[1]*ratio)+p[2]
        return np.r_[(controls[:,1]*abs(z)-values[:,0])/.0005,
                     (-np.angle(z)*180/np.pi-values[:,1])/.05]
    fit=least_squares(residual,[center,a['damping_ratio'],a['feedthrough']],
                      bounds=([2.,.02,0],[5.,.5,1.]),x_scale='jac',loss='soft_l1',f_scale=2.,max_nfev=600)
    p=fit.x
    if p[2]<.005:p[2]=0
    return map(float,p)


def calorimeter_review(lab,a,flag):
    from phybench.tasks.calorimeter_fault_diagnosis.model import advance,WATER_C
    cup=a['cup_heat_capacity_j_k'];loss,q=a['heat_loss_coefficients'][:2]
    tau=a['probe_time_constant_s'];specific=a['solid_specific_heat_j_kg_k']
    temperature=probe=20.;mass=75.;power=0.;solid=0.;mode='water'
    records=iter(lab.records)
    def check():
        e=next(records)
        if abs(e['value']-probe)>.06:
            flag({'reading_id':e['ids'][0]},'temperature')
    for c in lab._transcript:
        if c.get('type')!='tool_call':continue
        name=c['name'];kw=c['arguments']
        if name=='reference_bath':mode='bath';probe=20.;power=0.
        elif name=='fill_water':mass=kw['mass_g'];temperature=probe=20.;power=solid=0.;mode='water';check()
        elif name=='set_heater':power=kw['power_w']
        elif name=='replace_component':
            if kw['component']=='probe':tau=3.
            else:loss,q=.08,0.
        elif name=='add_solid':
            capacity=mass*WATER_C+cup;solid=.05*specific
            temperature=(20*capacity+60*solid)/(capacity+solid)
        elif name=='wait':
            dt=kw['seconds']
            if mode=='bath':probe=40+(probe-40)*math.exp(-dt/tau)
            else:temperature,probe=advance(temperature,probe,dt,mass*WATER_C+cup+solid,loss,tau,power,q)
            check()


def venturi_review(lab,a,flag):
    coeff=a['channel_coefficients'];tau=a['initial_tau_s']
    channel=float(coeff[0]);flow=0.;repaired=False;zero_adjustment=0.;records=iter(lab.records)
    for c in lab._transcript:
        if c.get('type')!='tool_call':continue
        name=c['name'];kw=c['arguments']
        if name=='set_flow':flow=kw['l_min']
        elif name in ('wait','collect'):
            pressure=a['a_pa_per_l_min']*flow+a['b_pa_per_l_min_squared']*flow**2
            equilibrium=(pressure if repaired else np.polynomial.polynomial.polyval(pressure/3500,coeff))-zero_adjustment
            channel=equilibrium+(channel-equilibrium)*math.exp(-kw['seconds']/(.75 if repaired else tau))
        elif name=='replace_line':repaired=True
        elif name=='zero_meter':zero_adjustment+=kw['correction_pa'];channel-=kw['correction_pa']
        elif name=='acquire':
            e=next(records)
            if abs(e['working']-channel)>4.:
                flag({'reading_id':e['ids'][0]},'working_pa')
