"""Developer baseline exclusion and held-out-domain checks; never candidate gates."""
import importlib,json,math,os,tempfile,time,sys,hashlib
from pathlib import Path
import numpy as np
from scipy.optimize import linprog

def gas_exclusion(lab):
    from phybench.tasks.gas_seal_diagnosis.model import R,TEMPERATURE_K,AMBIENT_PA
    rows=[r for i,r in enumerate(lab.records) if r['before_repair'] and r['hold_id']==1 and i not in lab._model.anomalies]
    t=np.array([r['time'] for r in rows]);p=np.array([r['pressure']*1000 for r in rows])
    design=np.column_stack([np.ones(len(t)),t])
    # For ANY initial charge and constant K, log(P-Pa)=intercept+slope*t.
    # Interval feasibility is global, not one local nonlinear optimizer's answer.
    def feasible(error):
        lower=np.log(np.maximum(p-error-AMBIENT_PA,1e-9));upper=np.log(p+error-AMBIENT_PA)
        fit=linprog([0.,0.],A_ub=np.r_[design,-design],b_ub=np.r_[upper,-lower],
                    bounds=[(None,None),(None,0.)],method='highs')
        return fit.success
    lo,hi=0.,10000.
    for _ in range(45):
        mid=(lo+hi)/2
        if feasible(mid):hi=mid
        else:lo=mid
    m=lab._model;volume=rows[0]['total_volume']*1e-6
    initial=m.initial_n*R*TEMPERATURE_K/volume-AMBIENT_PA
    def correct(time):
        decay=math.exp(-m.initial_k*R*TEMPERATURE_K*time/volume)
        return AMBIENT_PA+initial*decay/(1+m.initial_beta*initial/AMBIENT_PA*(1-decay))
    quantum=max(abs(correct(r['time'])-r['pressure']*1000) for r in rows)
    return dict(variant='pressure_dependent_conductance',observations=[dict(t=float(a),pressure_pa=float(b)) for a,b in zip(t,p)],
                baseline='arbitrary shared initial charge and nonnegative constant K; log excess affine with unrestricted intercept and nonpositive slope',
                baseline_minimax_error=hi/1000,baseline_gate=.1,baseline_units='kPa',
                corrected_normal_prediction_error=quantum/1000,normal_quantization_halfwidth=.1,
                corrected_prediction_source='developer initial truth and exact nonlinear dynamics, not agent evidence',
                corrected_domain_error=lab_result(lab)['outcome']['errors']['conductance_tolerance_units'],corrected_gate=1.,
                domain='entire public x=0.10..0.65, including unmeasured conditions; analytic extrema')

def lab_result(lab):
    return importlib.import_module('phybench.tasks.'+lab.task_id+'.evaluator').evaluate_episode(lab,lab.submitted_answer)

def venturi_exclusion(lab):
    m=lab._model
    # Independent preparations with identical original parameters and initial W=0.
    # All steps use identical elapsed time. For ANY shared positive tau, additive
    # zero and even unrestricted gain, the baseline response is affine in dp.
    # This excludes the family without restricting tau to its sampling range.
    api=importlib.import_module('phybench.tasks.venturi_meter_fault_diagnosis.robot_free')
    rows=[];all_events=[]
    for q in (0.,.3,.6,.95,1.3,1.7,1.9):
        with tempfile.TemporaryDirectory() as d:
            probe=api.create_lab(seed=lab.seed,difficulty=lab.difficulty,output_dir=d)
            assert probe._model.coefficients(True)==m.coefficients(True)
            probe.set_flow(q);probe.wait(120)
            for i in range(3):
                probe.acquire();record=dict(probe.records[-1]);record['anomalous']=i in probe._model.anomalies
                all_events.append(record)
                if not record['anomalous']:rows.append(record)
    x=np.array([r['reference'] for r in rows]);y=np.array([r['working'] for r in rows])
    d=np.column_stack([np.ones(len(x)),x])
    fit=linprog([0,0,1.],A_ub=np.r_[np.c_[d,-np.ones(len(x))],np.c_[-d,-np.ones(len(x))]],
                b_ub=np.r_[y,-y],bounds=[(None,None),(None,None),(0,None)],method='highs')
    assert fit.success,fit.message
    # Independent reference quantization <=.5 Pa; baseline slope unrestricted.
    # True dp is known to the developer, so additionally fit against exact dp to
    # remove any concern about horizontal quantization or free gain amplification.
    exact=np.array([m.a*r['flow']+m.b*r['flow']**2 for r in rows])
    d=np.column_stack([np.ones(len(exact)),exact])
    exact_fit=linprog([0,0,1.],A_ub=np.r_[np.c_[d,-np.ones(len(x))],np.c_[-d,-np.ones(len(x))]],
                      b_ub=np.r_[y,-y],bounds=[(None,None),(None,None),(0,None)],method='highs')
    assert exact_fit.success
    quantum=max(abs(float(np.polynomial.polynomial.polyval(dp/3500,m.coefficients(True)))-r['working']) for dp,r in zip(exact,rows))
    return dict(variant=f'power{m.power}_'+('positive' if m.initial_curvature>0 else 'negative'),
                observations=[dict(dp_display=float(a),working=float(b),flow=r['flow']) for a,b,r in zip(x,y,rows)],
                baseline='independently prepared W(0)=0, common t=120s: arbitrary shared affine gain/zero covers every shared positive tau, even outside sampled ranges',
                baseline_minimax_error=float(exact_fit.x[2]),display_dp_minimax_error=float(fit.x[2]),
                baseline_gate=2.,baseline_units='Pa',baseline_parameters=exact_fit.x[:2].tolist(),
                independent_probe_events=all_events,probe_calls_per_preparation=5,
                transient_bound='no baseline tau bound: at common elapsed time all baseline predictions are affine in dp; corrected L3/L4 tau<=1s gives negligible 120s tail',
                corrected_normal_prediction_error=quantum,normal_quantization_halfwidth=.5,
                corrected_prediction_source='developer nonlinear equilibrium; original L3/L4 tau<=1 s so 120s tail negligible',
                corrected_domain_error=lab_result(lab)['outcome']['errors']['initial_curve_pa'],corrected_gate=2.,
                domain='entire dp=0..2500 Pa including unmeasured conditions; polynomial extrema')

def main():
    rows=[];start=time.time()
    out=Path(os.environ.get('DIAGNOSIS_AUDIT_OUTPUT','runs/experiment-audit-20261124-diagnosis-next-two'))
    invocation=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=start,
                    source_file=str(Path(__file__).resolve()),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'science-invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    for task,check in [('gas_seal_diagnosis',gas_exclusion),('venturi_meter_fault_diagnosis',venturi_exclusion)]:
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in ('L3','L4'):
            for seed in list(range(20))+[71,137,503,917]:
                with tempfile.TemporaryDirectory() as d:
                    lab=api.create_lab(seed=seed,difficulty=level,output_dir=d);api.reference_solve(lab)
                    row=check(lab);row.update(task=task,level=level,seed=seed,reference_success=lab_result(lab)['passed'])
                    rows.append(row)
    path=out/'science-matrix.json'
    path.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    for task in sorted({r['task'] for r in rows}):
        group=[r for r in rows if r['task']==task]
        print(task,len(group),'minimum baseline',min(r['baseline_minimax_error'] for r in group),'max corrected',max(r['corrected_domain_error'] for r in group),flush=True)
    assert all(r['baseline_minimax_error']>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] and r['corrected_normal_prediction_error']<=r['normal_quantization_halfwidth']+1e-8 and r['reference_success'] for r in rows)
    assert len({r['variant'] for r in rows if r['task']=='venturi_meter_fault_diagnosis'})==4
    invocation.update(elapsed_seconds=time.time()-start,exit_code=0)
    (out/'science-invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
if __name__=='__main__':main()
