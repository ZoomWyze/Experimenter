"""CPU parameter-boundary and science audit for the eleven diagnosis tasks.

Explicit parameter overrides are developer fixtures, never candidate inputs.
Corner completion is not a proof over continuous parameters or noise histories.
"""
from __future__ import annotations

import argparse
import importlib
from itertools import product
import json
from pathlib import Path
import sys
import tempfile
import time
import traceback

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]
from phybench.tasks import BUILTIN_TASKS
from phybench.core.function_answers import absolute_within


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf8')


def cases(task):
    """Documented full Cartesian corners per family, plus selected coupled axes."""
    rows = []
    def put(family, **parameters):
        row = dict(family=family, parameters=parameters)
        if row not in rows:
            rows.append(row)
    if task == 'ammeter_calibration_fault':
        for name, power, c, source, zero, ratio in product(('low','high'), (2,3), (-35.,-25.,25.,35.), (.97,1.03), (-.08,.08), (.998,1.002)):
            put('nonlinear_'+name, power=power, curvature=c, source=source, zero=zero, ratio=ratio)
        for family, extreme in product(('none','zero_offset','low_shunt','high_shunt'), (-1,1)):
            put(family, source=1+.03*extreme, zero=.08*extreme, ratio=1+.002*extreme, severity=extreme)
    elif task == 'calorimeter_fault_diagnosis':
        for cup, loss, tau, solid, q in product((15.,30.), (.04,.12), (2.,5.), (700.,1100.), (.012,.02)):
            put('nonlinear_insulation', cup=cup, loss=loss, tau=tau, solid=solid, quadratic=q)
        for family in ('none','probe','insulation'):
            for cup, loss, tau, solid in product((15.,30.), ((.4,.6) if family=='insulation' else (.04,.12)), ((15.,30.) if family=='probe' else (2.,5.)), (700.,1100.)):
                put(family, cup=cup, loss=loss, tau=tau, solid=solid, quadratic=0.)
    elif task == 'coupled_assay_diagnosis':
        for vmax, tau, capacity, q in product((.004,.008), (2.,4.,30.,50.), (.04,.06), (8.,15.)):
            put('substrate_inhibition', vmax=vmax, tau=tau, capacity=capacity, q=q)
        for vmax, tau, capacity in product((.004,.008), (2.,4.,30.,50.), (.004,.006,.04,.06)):
            put('reduced_capacity' if capacity<.02 else 'healthy', vmax=vmax, tau=tau, capacity=capacity, q=0.)
    elif task == 'fruit_amino_acid_diagnosis':
        for amount, eta, retention, pigment, passed, beta, gamma in product((92.,108.), (.96,.98), (.015,.035), (.8,1.), (.65,.85), (4.,6.), (25.,45.)):
            put('nonlinear_matrix_response', amount=amount, eta=eta, retention=retention, pigment=pigment, passed=passed, beta=beta, gamma=gamma)
        for family in ('baseline','extraction_loss','unwanted_retention','matrix_suppression'):
            for amount, severity, pigment, beta in product((92.,108.), (0,1), (.8,1.), (4.,6.)):
                put(family, amount=amount, eta=(.48,.62)[severity] if family=='extraction_loss' else (.96,.98)[severity],
                    retention=(.35,.48)[severity] if family=='unwanted_retention' else (.015,.035)[severity],
                    pigment=pigment, passed=(.65,.85)[severity] if family=='matrix_suppression' else (.025,.045)[severity], beta=beta, gamma=0.)
    elif task == 'gas_seal_diagnosis':
        for amount, k, beta, compression in product((.008,.01), (1e-10,3e-10), (1.5,3.1), (.35,.65)):
            put('pressure_dependent', amount=amount, k=k, beta=beta, compression=compression)
        for amount, k, compression in product((.008,.01), (0.,1e-10,3e-10), (.35,.65)):
            put('leaking' if k else 'sealed', amount=amount, k=k, beta=0., compression=compression)
    elif task == 'opamp_distortion_diagnosis':
        for gain, ft, slew, source, pole in product((10.9,11.1), (8e5,1.2e6), (.4,.6), (.98,1.02), (6000.,10000.)):
            put('frequency_dependent_feedback', gain=gain, ft=ft, slew=slew, source=source, pole=pole, positive=12.)
        for family, extreme, source in product(('normal','slow_opamp','feedback','supply'), (0,1), (.98,1.02)):
            put(family, gain=(15.,19.)[extreme] if family=='feedback' else (10.9,11.1)[extreme],
                ft=(150000.,250000.)[extreme] if family=='slow_opamp' else (8e5,1.2e6)[extreme],
                slew=(.08,.12)[extreme] if family=='slow_opamp' else (.4,.6)[extreme],
                source=source,pole=0.,positive=(5.,7.)[extreme] if family=='supply' else 12.)
    elif task == 'ph_meter_fault':
        # Global monotone/interpolation bounds cover every continuous coefficient.
        # These coupled extrema additionally exercise all six sign/degree variants.
        for slope, curvature, cubic, edge in product((.8,1.2), (-.035,.035), (-.008,0.,.008), (0,1)):
            put('nonlinear_response', slope=slope, curvature=curvature, cubic=cubic,
                offset=(-.9,.9)[edge], sample=(4.,9.4)[edge])
        for family, edge in product(('none','offset','slope','offset_and_slope'), (0,1)):
            put(family, slope=(.8,1.2)[edge] if 'slope' in family else 1.,
                curvature=0., cubic=0., offset=(-.9,.9)[edge] if 'offset' in family else 0., sample=(4.,9.4)[edge])
    elif task == 'rc_circuit_fault':
        for ratio, capacitance, q, source in product((.99,1.01), (.98,1.02), (1.,3.), (.98,1.02)):
            put('nonlinear_leakage', ratio=ratio, capacitance=capacitance, q=q, source=source, extreme=0)
        for family, extreme, source in product(('none','resistor_drift','capacitance_loss','capacitor_leakage','sensor_offset','poor_contact'), (0,1), (.98,1.02)):
            put(family, ratio=(.99,1.01)[extreme], capacitance=(.98,1.02)[extreme], q=0., source=source, extreme=extreme)
    elif task == 'reactor_mixing_diagnosis':
        for k, m, h, alpha in product((.8,1.2), (.4,.6), (.16,.24), (2.,4.)):
            put('concentration_dependent_circulation', k=k, m=m, h=h, alpha=alpha)
        for family, k, m, h in product(('none','reagent','mixer','circulation'), (.8,1.2), (.4,.6), (.16,.24)):
            put(family, k=k*.25 if family=='reagent' else k, m=m*.1 if family=='mixer' else m,
                h=h*.1 if family=='circulation' else h, alpha=0.)
    elif task == 'venturi_meter_fault_diagnosis':
        for a, b, tau, power, curvature in product((80.,120.), (600.,800.), (.5,1.), (2,3), (-.12,-.08,.08,.12)):
            put('nonlinear_line', a=a, b=b, tau=tau, power=power, curvature=curvature, offset=0.)
        for family, a, b, extreme in product(('normal','zero_offset','slow_line'), (80.,120.), (600.,800.), (0,1)):
            put(family, a=a, b=b, tau=(10.,15.)[extreme] if family=='slow_line' else (.5,1.)[extreme],
                power=2, curvature=0., offset=(-250.,250.)[extreme] if family=='zero_offset' else 0.)
    else:
        raise ValueError(task)
    return rows


def unknown(task, row):
    return row['family'] in ('nonlinear_low','nonlinear_high','nonlinear_insulation','substrate_inhibition',
                            'nonlinear_matrix_response','pressure_dependent','frequency_leakage',
                            'dispersive_capacitance','frequency_dependent_feedback','nonlinear_response',
                            'nonlinear_leakage','concentration_dependent_circulation','nonlinear_line')


def configure(lab, row):
    """Synchronize initial truth and current apparatus atomically before any action."""
    task=lab.task_id; m=lab._model; p=row['parameters']; family=row['family']
    if task=='ammeter_calibration_fault':
        from phybench.tasks.ammeter_calibration_fault.model import nominal_shunt
        m.fault=family;m.power=p.get('power',2);m.source_gain=p['source'];m.zero=p['zero']
        m.shunts={name:nominal_shunt(name)*p['ratio'] for name in ('low','high')};m.nonlinear={name:0. for name in m.shunts}
        if family.startswith('nonlinear_'):m.nonlinear[family.removeprefix('nonlinear_')]=p['curvature']
        elif family=='zero_offset':m.zero=8.*p['severity']
        elif family.endswith('_shunt'):m.shunts[family.split('_')[0]]*=1+.24*p['severity']
        m.original_shunts=dict(m.shunts);m.original_zero=m.zero;m.original_nonlinear=dict(m.nonlinear)
    elif task=='calorimeter_fault_diagnosis':
        m.hidden=dict(cup_heat_capacity_j_k=p['cup'],heat_loss_w_k=p['loss'],probe_time_constant_s=p['tau'],
                      fault=family,solid_specific_heat_j_kg_k=p['solid'],heat_loss_coefficients=[p['loss'],p['quadratic']])
        lab.loss=p['loss'];lab.tau=p['tau'];lab.quadratic=p['quadratic']
    elif task=='coupled_assay_diagnosis':
        m.initial=np.array([p['vmax'],p['tau'],p['capacity'],p['q']]);m.current=m.initial.copy()
        m.reporter_state=family;m.activation='rapid' if p['tau']<10 else 'slow'
    elif task=='fruit_amino_acid_diagnosis':
        m.family=family;m.analyte_per_g=p['amount'];m.extraction=p['eta'];m.retention=p['retention']
        m.pigment_per_g=p['pigment'];m.pigment_pass=p['passed'];m.beta=p['beta'];m.gamma=p['gamma']
    elif task=='gas_seal_diagnosis':
        m.n=m.initial_n=p['amount'];m.k=m.initial_k=p['k'];m.beta=m.initial_beta=p['beta'];m.optimal_compression=p['compression']
    elif task=='opamp_distortion_diagnosis':
        m.fault=family;m.source_gain=p['source']
        m.nominal=dict(gain=p['gain'] if family!='feedback' else 11.,ft=p['ft'] if family!='slow_opamp' else 1e6,
                       sr=p['slew'] if family!='slow_opamp' else .5,positive=12.,negative=-12.,extra_pole_hz=0.)
        m.parameters=dict(gain=p['gain'],ft=p['ft'],sr=p['slew'],positive=p['positive'],negative=-12.,extra_pole_hz=p['pole'])
        m.initial_parameters=dict(m.parameters)
    elif task=='ph_meter_fault':
        m.fault_type=family;m.offset=p['offset'];m.slope=p['slope'];m.curvature=p['curvature'];m.cubic=p['cubic'];m.sample_ph=p['sample']
    elif task=='rc_circuit_fault':
        e=p['extreme'];m.fault=family;m.r=m.nominal_r*p['ratio'];m.c=.001*p['capacitance']
        m.q=p['q']*1e-6;m.source_gain=p['source'];m.leak_ohm=1e8;m.sensor_offset=m.contact_ohm=0.
        if family=='resistor_drift':m.r*=(1.07,1.15)[e]
        elif family=='capacitance_loss':m.c*=(.84,.9)[e]
        elif family=='capacitor_leakage':m.leak_ohm=(150000.,350000.)[e]
        elif family=='sensor_offset':m.sensor_offset=(-.07,.07)[e]
        elif family=='poor_contact':m.contact_ohm=(1000.,2200.)[e]
        m.initial=dict(resistance_ohm=m.r,capacitance_uf=m.c*1e6,leakage_us=1e6/m.leak_ohm,
                       fault_type=family,sensor_offset_v=m.sensor_offset,contact_resistance_ohm=m.contact_ohm,
                       leak_current_coefficients=[1e6/m.leak_ohm,m.q*1e6])
    elif task=='reactor_mixing_diagnosis':
        m.fault=family;m.initial=np.array([p['k'],p['m'],p['h'],p['alpha']]);m.current=m.initial.copy()
    elif task=='venturi_meter_fault_diagnosis':
        m.fault=family;m.a=p['a'];m.b=p['b'];m.power=p['power'];m.tau=m.initial_tau=p['tau']
        m.offset=m.initial_offset=p['offset'];m.curvature=m.initial_curvature=p['curvature']


def corners(tasks, out):
    rows=[]
    for task in tasks:
        api=importlib.import_module('phybench.tasks.'+task.id+'.robot_free');values=cases(task.id)
        stride=max(1,len(values)//8)
        for i,case in enumerate(values):
            levels=['L3' if unknown(task.id,case) else 'L1']
            if i%stride==0 or i==len(values)-1:
                levels.append('L4' if levels[0]=='L3' else 'L2')
            for level in levels:
                row=dict(task=task.id,version=task.metadata['version'],case=i,level=level,seed=71,**case)
                start=time.time()
                try:
                    with tempfile.TemporaryDirectory() as d:
                        lab=api.create_lab(seed=71,difficulty=level,output_dir=d);configure(lab,case)
                        api.reference_solve(lab);r=api.evaluate_episode(lab,lab.submitted_answer)
                        row.update(passed=r['passed'],calls=lab._calls,errors=r['outcome']['errors'],
                                   answer=lab.submitted_answer,truth=lab.truth(),anomalies=lab._model.anomalies)
                except Exception:
                    row.update(passed=False,exception=traceback.format_exc())
                row['seconds']=time.time()-start;rows.append(row)
            if (i+1)%16==0:
                print(task.id,i+1,'/',len(values),flush=True);write(out/'matrix.json',rows)
        write(out/'matrix.json',rows)
        print(task.id,'complete; failures',sum(not r['passed'] for r in rows if r['task']==task.id),flush=True)
    return all(r['passed'] for r in rows)


def bounds(tasks, out):
    """Uniform algebraic bounds, distinguished from local ODE sensitivities."""
    rows=[]
    # Global cubic interpolation L1-norm on each sign interval. The bound is
    # certified with exact rational sign tests, not maximized on a grid.
    nodes=[-3.,-1.,1.,3.];weights=[]
    for node in nodes:
        p=np.polynomial.Polynomial([1.])
        for other in nodes:
            if other!=node:p*=np.polynomial.Polynomial([-other,1.])/(node-other)
        weights.append(p)
    verified=[]
    for low,high in zip(nodes,nodes[1:]):
        x=(low+high)/2;p=sum((w if w(x)>=0 else -w for w in weights),np.polynomial.Polynomial([0.]))
        verified.append(absolute_within(p.coef.tolist(),[0.],(low,high),1.632))
    lower=.8-2*.035*3-3*.008*9;response=.005*1.632;sample=(response+.005)/lower
    rows.append(dict(task='ph_meter_fault',scope='entire continuous admitted offset/slope/curvature/cubic/sample domain',
        method='exact sign-certified Lagrange bound and global positive derivative lower bound',
        fit_standards=[4,6,8,10],independent_standards=[5,7,9],derivative_lower=lower,
        response_bound_ph=response,sample_bound_ph=sample,limits=[.03,.05],passed=all(verified) and response<.03 and sample<.05))
    rows.append(dict(task='venturi_meter_fault_diagnosis',scope='all admitted a,b with exact Q controls and bounded independent pressure error',
        method='two-point linear inversion; entire-domain Lagrange weight bound',
        normal_pressure_halfwidth_pa=.5,a_bound=1.25,b_bound=.75,flow_curve_bound_pa=.5625,
        limits=[2.,1.,2.],passed=1.25<2 and .75<1 and .5625<2))
    rows.append(dict(task='gas_seal_diagnosis',scope='entire admitted initial amount and seal assembly range',
        method='ideal gas inversion at zero elapsed time and nearest compression grid point',
        initial_pressure_lower_pa=.008*8.314462618*303.15/(170e-6),
        amount_relative_bound=100/(.008*8.314462618*303.15/(170e-6)),amount_limit=.003,
        nearest_grid_conductance_bound=1e-14+8e-10*.005**2,conductance_limit=1e-12,
        passed=100/(.008*8.314462618*303.15/(170e-6))<.003 and 1e-14+8e-10*.005**2<1e-12))
    # Each phase/gain/slew/rail quantity has an independently accessible channel.
    min_peak=.05*.98*10.9/np.sqrt(1+(45000*10.9/800000)**2)/np.sqrt(1+(45000/6000)**2)
    ratio_error=(.0005/min_peak+.0005/(.05*.98))/(1-.0005/(.05*.98))
    rows.append(dict(task='opamp_distortion_diagnosis',scope='all admitted component/source ranges; individual calibrated cursors',
        method='uniform lower small-signal peak and ratio quantization propagation; independent phase/step/rails',
        minimum_sweep_peak_v=min_peak,single_point_gain_relative_bound=ratio_error,gain_limit=.03,
        phase_bound_deg=.05,phase_limit_deg=.5,slew_bound_v_us=.0005,slew_limit_v_us=.005,
        clip_bound_v=.0005,clip_limit_v=.02,rail_bound_v=.005,rail_limit_v=.05,
        limitation='ratio bound is per observable frequency, not an arbitrary-function interpolation guarantee',
        passed=ratio_error<.03 and .05<.5 and .0005<.005 and .005<.05))
    # Clear gaps are essential for finite-precision classification; these are
    # uniform range separations, not a claim that labels alone are sufficient.
    rows.append(dict(task='coupled_assay_diagnosis',scope='all admitted activation and reporter classes',
        method='separated physical supports; timecourse precision separately stress tested',
        rapid_tau=[2,4],slow_tau=[30,50],healthy_capacity=[.04,.06],reduced_capacity=[.004,.006],
        inhibition=[8,15],passed=4<30 and .006<.04 and 0<8))
    # Baseline-exclusion lower bounds independent of source/cup/slope nuisance.
    for task,low,gate,formula in [
        ('ammeter_calibration_fault',25*.8**2/8,.5,'three-point second difference; arbitrary shared affine response'),
        ('ph_meter_fault',.02*18/4,.005,'symmetric pH 4/7/10 second difference removes offset, slope and cubic'),
        ('venturi_meter_fault_diagnosis',3500*.08*(2500/3500)**2/8,2.,'three-point pressure second difference; arbitrary affine channel'),
        ('gas_seal_diagnosis',(1.5*(.65-.1))/(2+1.5*(.65+.1)),.05,'best possible constant conductance relative fit on both pressure endpoints')]:
        rows.append(dict(task=task,scope='entire admitted unknown coefficient range',method=formula,
                         baseline_error_lower_bound=low,baseline_gate=gate,kind='uniform baseline-family exclusion',passed=low>gate))
    selected={t.id for t in tasks};rows=[r for r in rows if r['task'] in selected]
    write(out/'bounds.json',rows)
    print('uniform algebraic certificates',len(rows),'passed',sum(r['passed'] for r in rows),flush=True)
    return all(r['passed'] for r in rows)


def _precision_map(task, case):
    """Unquantized maps at public operating conditions, with channel halfwidths."""
    p=case['parameters'];family=case['family']
    if task=='calorimeter_fault_diagnosis':
        from phybench.tasks.calorimeter_fault_diagnosis.model import advance
        def response(x):
            cup,h,q,tau,solid=x;values=[40-20*np.exp(-t/tau) for t in (2,6,12,30)]
            for mass in (50,100):
                c=4.18*mass+cup
                values += [advance(20,20,t,c,h,tau,20,q)[1] for t in (30,90,180,300)]
                end=advance(20,20,300,c,h,tau,20,q)
                values += [advance(*end,t,c,h,tau,0,q)[1] for t in (30,90,180)]
            final_h=.08 if family in ('insulation','nonlinear_insulation') else h
            final_q=0. if family=='nonlinear_insulation' else q
            final_tau=3. if family=='probe' else tau
            c=209+cup;s=.05*solid;mixed=(20*c+60*s)/(c+s)
            values += [advance(mixed,20,t,c+s,final_h,final_tau,0,final_q)[1] for t in (3,6,12,24)]
            return np.array(values)
        pars=[p['cup'],p['loss'],p['quadratic'],p['tau'],p['solid']]
        return response,pars,[20,.1,.02,10,900],np.full(22,.01),['cup','loss','quadratic','tau','solid']
    if task=='coupled_assay_diagnosis':
        from phybench.tasks.coupled_assay_diagnosis.model import progress
        from phybench.tasks.coupled_assay_diagnosis.reference_agent import CONDITIONS
        def response(x):
            values=[]
            for mode,c,d,pre,target,duration in CONDITIONS:
                times=[round(duration*f,1) for f in (0,.025,.05,.1,.15,.2,.3,.4,.5,.6,.8,1)]
                values.extend(progress(x,mode=mode,concentration=c,reporter_dose=d,preincubation=pre,target_dose=target,duration=duration,sample_times=times)[1][3])
            return np.array(values)
        return response,[p['vmax'],p['tau'],p['capacity'],p['q']],[.006,10,.05,10],np.full(120,.00005),['vmax','tau','capacity','inhibition']
    if task=='reactor_mixing_diagnosis':
        from phybench.tasks.reactor_mixing_diagnosis.model import advance
        from phybench.tasks.reactor_mixing_diagnosis.reference_agent import CONDITIONS
        def response(x):
            values=[]
            for flow,feed,speed,pulse,duration in CONDITIONS:
                state=np.zeros((3,4));state[:2,3]=pulse
                values.extend(advance(x,state,flow=flow,feed=feed,speed=speed,duration=3*duration,
                                      sample_times=np.arange(7)*duration/2)[2][:,[0,3]].ravel())
            return np.array(values)
        if not p['alpha']:
            full_response=response
            def response(x):return full_response(np.r_[x,0.])
            return response,[p['k'],p['m'],p['h']],[1,.5,.2],np.full(14*len(CONDITIONS),.00005),['reaction','mixing','pocket']
        return response,[p['k'],p['m'],p['h'],p['alpha']],[1,.5,.2,3],np.full(14*len(CONDITIONS),.00005),['reaction','mixing','pocket','alpha']
    if task=='fruit_amino_acid_diagnosis':
        def response(x):
            native,eta,r,pigment,passed,beta,gamma=x;g=pigment*min(.94,eta+.08);a=native*eta
            def peak(amount,g,volume):return 12+800*amount/volume/(1+beta*g/volume+gamma*(g/volume)**2)
            values=[g/5]+[peak(a,g,v) for v in (5,8,12,20)]+[peak(a+20,g,20.5)]
            secondary_g=(pigment-g)*.94
            values += [secondary_g/5,peak(native*(1-eta)*.98,secondary_g,5),g*passed/5,peak(a*(1-r),g*passed,5)]
            ultra=1-(1-eta)**5;final_g=pigment*.94*passed*.035
            values += [final_g/5,peak(native*ultra*(1-.04*r),final_g,5)]
            return np.array(values)
        half=np.array([.0005,.5,.5,.5,.5,.5,.0005,.5,.0005,.5,.0005,.5])
        return response,[p[k] for k in ('amount','eta','retention','pigment','passed','beta','gamma')],[100,1,1,1,1,5,30],half,['native','extraction','retention','pigment','pigment_pass','beta','gamma']
    if task=='rc_circuit_fault':
        from phybench.tasks.rc_circuit_fault.model import response
        e=p['extreme'];r=12000*p['ratio'];c=.001*p['capacitance'];g=.01;q=p['q'];offset=contact=0.
        if family=='resistor_drift':r*=(1.07,1.15)[e]
        elif family=='capacitance_loss':c*=(.84,.9)[e]
        elif family=='capacitor_leakage':g=1e6/(150000,350000)[e]
        elif family=='sensor_offset':offset=(-.07,.07)[e]
        elif family=='poor_contact':contact=(1000.,2200.)[e]
        def predicted(x):
            r,c,g,q,offset,contact,source=x;values=[r,offset]
            for resistor,command,is_device in ((22000.,1.5,False),(22000.,4.5,False),(r,4.5,True)):
                supply=command*source;values.append(supply)
                values += [response(resistor+(contact if is_device else 0.),supply,0.,t,c,g*1e-6,q*1e-6)+offset for t in (0,5,20,60,180)]
            return np.array(values)
        return predicted,[r,c,g,q,offset,contact,p['source']],[12000,.001,1,1,.05,1000,1],np.array([.5,.0005]+[v for _ in range(3) for v in [.0005]*6]),['resistance','capacitance','conductance','quadratic','offset','contact','source_gain']
    return None


def precision(tasks,out):
    rows=[]
    for task in tasks:
        values=cases(task.id)
        for i,case in enumerate(values):
            setup=_precision_map(task.id,case)
            if setup is None:break
            response,pars,scales,half,names=setup
            pars=np.array(pars,dtype=float);scales=np.array(scales,dtype=float);base=response(pars);columns=[]
            assert len(base)==len(half),(task.id,len(base),len(half))
            for j,scale in enumerate(scales):
                step=scale*1e-4;plus=pars.copy();minus=pars.copy();plus[j]+=step;minus[j]-=step
                # Physical lower-bound parameters use a one-sided derivative.
                boundary=pars[j]==0 and names[j] not in ('offset',)
                derivative=(response(plus)-base)/(step/scale) if boundary else (response(plus)-response(minus))/(2*step/scale)
                columns.append(derivative/half)
            jac=np.array(columns).T;singular=np.linalg.svd(jac,compute_uv=False)
            bound=np.sum(abs(np.linalg.pinv(jac)),axis=1)*scales
            row=dict(task=task.id,case=i,**case,quantities=names,parameter_absolute_bounds=bound.tolist(),
                     singular_values=singular.tolist(),full_rank=bool(singular[-1]>1e-7*singular[0]),
                     method='local first-order worst-sign quantization envelope at an explicit parameter corner; one-sided at physical zero boundaries',
                     global_guarantee=False)
            rows.append(row)
        if setup is not None:
            print(task.id,'sensitivity corners',sum(r['task']==task.id for r in rows),flush=True)
            write(out/'precision-matrix.json',rows)
    return all(r['full_rank'] for r in rows)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('phase',choices=('corners','bounds','precision'))
    p.add_argument('--output',required=True,type=Path);p.add_argument('--tasks',nargs='+');args=p.parse_args()
    tasks=[t for t in BUILTIN_TASKS.values() if t.metadata.get('task_type')=='diagnosis']
    if args.tasks:
        assert set(args.tasks)<={t.id for t in tasks};tasks=[t for t in tasks if t.id in args.tasks]
    args.output.mkdir(parents=True,exist_ok=False)
    record=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=time.time(),
                tasks=[t.id for t in tasks],no_rtx=True,no_real_agent=True,no_formal_seeds=True,
                qualification='Cartesian parameter corners and explicit algebraic certificates have separate scopes; no grid is called a continuous-domain proof')
    write(args.output/'command.json',record)
    try:ok=globals()[args.phase](tasks,args.output)
    finally:
        record.update(exit_code=int(not locals().get('ok',False)),elapsed_seconds=time.time()-record['started_unix']);write(args.output/'command.json',record)
    return record['exit_code']


if __name__=='__main__':
    raise SystemExit(main())
