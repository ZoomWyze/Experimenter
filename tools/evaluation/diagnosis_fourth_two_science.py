"""Developer global baseline exclusions; these are never candidate evidence gates."""
import importlib,json,os,sys,tempfile,time
from pathlib import Path
import numpy as np
from scipy.optimize import linprog
from scipy.integrate import solve_ivp

def minimax_affine(x,y):
    design=np.column_stack([np.ones(len(x)),x]);ones=np.ones(len(x))
    fit=linprog([0,0,1.],A_ub=np.r_[np.c_[design,-ones],np.c_[-design,-ones]],b_ub=np.r_[y,-y],
        bounds=[(None,None),(None,None),(0,None)],method='highs')
    assert fit.success,fit.message
    return float(fit.x[2]),fit.x[:2].tolist()

def calorimeter(lab):
    api=importlib.import_module('phybench.tasks.calorimeter_fault_diagnosis.robot_free');m=lab._model;t=m.hidden
    events=[];clean=[];integrator_errors=[]
    for power in (2.,5.,8.,11.,14.,17.,20.):
        with tempfile.TemporaryDirectory() as d:
            p=api.create_lab(seed=lab.seed,difficulty=lab.difficulty,output_dir=d)
            assert p._model.hidden==t
            p.fill_water(50);p.set_heater(power)
            for i in range(9):
                p.wait(300 if i==0 else 0);event=p._model.display_index-1
                row=dict(power_w=power,time_s=300,mass_g=50,display=p.records[-1]['value'],
                         physical_probe=p.probe,event=event,anomaly=event in p._model.anomalies)
                events.append(row)
                if not row['anomaly']:clean.append(row)
            capacity=50*4.18+t['cup_heat_capacity_j_k'];h,q=t['heat_loss_coefficients'];tau=t['probe_time_constant_s']
            def ode(seconds,state):
                actual,probe=state;x=actual-20
                return [(power-h*x-q*x*x)/capacity,(actual-probe)/tau]
            independent=solve_ivp(ode,(0,300),[20,20],rtol=1e-10,atol=1e-11).y[:,-1]
            integrator_errors.append(float(max(abs(independent-[p.temperature,p.probe]))))
    error,params=minimax_affine(np.array([r['power_w'] for r in clean]),np.array([r['display'] for r in clean]))
    return dict(variant='quadratic_heat_loss',baseline='arbitrary shared C,H,tau and optional sensor zero: fixed elapsed fresh ambient-water probe response is affine in delivered power; unrestricted intercept/slope supersets the baseline, no sampling-range bound',
        baseline_minimax_error=error,baseline_gate=.01,baseline_units='degC',baseline_parameters=params,
        independent_probe_events=events,probe_calls_per_preparation=11,
        corrected_normal_prediction_error=max(abs(r['display']-r['physical_probe']) for r in clean),normal_quantization_halfwidth=.01,
        independent_ode_error_c=max(integrator_errors),independent_ode_gate_c=1e-6,
        corrected_gate=.20,domain='entire excess temperature x=0..20 K; heat-loss polynomial extrema including unmeasured conditions')

def opamp(lab):
    api=importlib.import_module('phybench.tasks.opamp_distortion_diagnosis.robot_free')
    from phybench.tasks.opamp_distortion_diagnosis.model import inverse_gain_coefficients
    t=lab._model.initial_parameters;events=[];clean=[];slopes=[]
    with tempfile.TemporaryDirectory() as d:
        p=api.create_lab(seed=lab.seed,difficulty=lab.difficulty,output_dir=d);p.set_amplitude(.05)
        p.measure_rails();rails={r['instrument']:r['value'] for r in p._latest.values()}
        for f in (500.,3000.,8000.,20000.,45000.):
            p.set_frequency(f)
            for _ in range(9):
                p.acquire_scope();i=len(p.acquisitions)-1
                r={k:v['value'] for k,v in p._latest.items()};z=(f/10000)**2
                vin=.05*p._model.source_gain;true=vin/np.sqrt(np.polynomial.polynomial.polyval(z,inverse_gain_coefficients(t)))
                row=dict(frequency_hz=f,input_display=r['input_peak_v'],exact_input=vin,
                         display=r['output_fundamental_v'],true_output=float(true),max_slope=r['slope_v_per_us'],
                         maximum=r['output_max_v'],minimum=r['output_min_v'],event=i,anomaly=i in p._model.anomalies)
                events.append(row);slopes.append(r['slope_v_per_us'])
                if not row['anomaly']:clean.append(row)
        p.set_frequency(20000);p.set_amplitude(1.2);p.acquire_scope()
        stress={k:v['value'] for k,v in p._latest.items()}
    x=np.array([(r['frequency_hz']/10000)**2 for r in clean]);y=np.array([r['display'] for r in clean])
    vin=np.array([r['exact_input'] for r in clean]);design=np.column_stack([np.ones(len(x)),x])
    # |Y-Vin/sqrt(a+b*z)| <= e is a pair of linear interval constraints on a,b.
    # Free signs only enlarge the family; feasible predictions remain positive at all samples.
    def feasible(e):
        low=(vin/(y+e))**2;high=(vin/np.maximum(y-e,1e-12))**2
        return linprog([0.,0.],A_ub=np.r_[design,-design],b_ub=np.r_[high,-low],bounds=[(None,None),(None,None)],method='highs').success
    lo,hi=0.,.1
    for _ in range(42):
        mid=(lo+hi)/2
        if feasible(mid):hi=mid
        else:lo=mid
    # Any baseline matching rails and the stress slope cannot clip/slew in these small sweeps.
    assert max(slopes)+.0005<stress['slope_v_per_us']-.0005
    rail_margin=min(rails['positive_rail_v']-2,abs(rails['negative_rail_v']+2))-.005
    assert max(abs(r['maximum']) for r in clean)+.0005<rail_margin
    return dict(variant='additional_dynamic_pole',extra_pole_hz=t['extra_pole_hz'],
        baseline='one shared gain/ft: inverse squared gain affine in z=(f/10000)^2; global interval LP with unrestricted a,b; measured rails/stress slope independently exclude clipping/slew in the small sweeps',
        baseline_minimax_error=hi,baseline_gate=.0005,baseline_units='V',independent_probe_events=events,
        rails=rails,stress=stress,small_slope_upper=max(slopes)+.0005,baseline_slew_lower=stress['slope_v_per_us']-.0005,
        normal_quantization_halfwidth=.0005,corrected_normal_prediction_error=max(abs(r['display']-r['true_output']) for r in clean),
        corrected_gate=.03,domain='entire 100..45000 Hz; relative gain error at analytic ratio extrema including unseen frequencies')

def main():
    out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);start=time.time();rows=[]
    invocation=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=start)
    (out/'science-invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    for task,certificate in [('calorimeter_fault_diagnosis',calorimeter),('opamp_distortion_diagnosis',opamp)]:
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in ('L3','L4'):
            for seed in list(range(20))+[71,137,503,917]:
                with tempfile.TemporaryDirectory() as d:
                    lab=api.create_lab(seed=seed,difficulty=level,output_dir=d);api.reference_solve(lab)
                    result=api.evaluate_episode(lab,lab.submitted_answer);r=certificate(lab)
                    r.update(task=task,level=level,seed=seed,reference_success=result['passed'],
                        corrected_domain_error=result['outcome']['errors']['heat_loss_w' if task.startswith('calorimeter') else 'gain_relative'],
                        candidate_evidence_gate=False,corrected_prediction_source='developer exact dynamics for normal-display certificate; reference inferred final relation tested over continuous public domain')
                    rows.append(r)
            print(task,level,'completed',flush=True)
    (out/'science-matrix.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    assert all(r['reference_success'] and r['baseline_minimax_error']>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] and
               r['corrected_normal_prediction_error']<=r['normal_quantization_halfwidth']+1e-8 and r.get('independent_ode_error_c',0)<=r.get('independent_ode_gate_c',0) for r in rows)
    invocation.update(exit_code=0,elapsed_seconds=time.time()-start)
    (out/'science-invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    print([(task,min(r['baseline_minimax_error'] for r in rows if r['task']==task),max(r['corrected_domain_error'] for r in rows if r['task']==task)) for task in sorted({r['task'] for r in rows})])
if __name__=='__main__':main()
