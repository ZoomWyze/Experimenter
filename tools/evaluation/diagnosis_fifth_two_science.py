"""Developer baseline-family exclusion; candidate answers have no evidence gates."""
import importlib,json,os,sys,tempfile,time
from pathlib import Path
import numpy as np
from scipy.optimize import linprog

def assay_certificate(lab):
    api=importlib.import_module('phybench.tasks.coupled_assay_diagnosis.robot_free')
    events=[];normal=[]
    with tempfile.TemporaryDirectory() as directory:
        p=api.create_lab(seed=lab.seed,difficulty=lab.difficulty,output_dir=directory)
        for c in (.2,.35,.5,.65,.8,1.):
            for repeat in range(2):
                p.set_reporter(.5);p.precondition_target(0);p.prepare_sample('challenge',c);p.start_assay(1.)
                p.acquire(20);event=len(p.events)-1
                values=[r['value'] for r in p.reference_readings()[-8:] if r['instrument']=='absorbance']
                for point,(t,value) in enumerate(zip((0,5,10,20),values)):
                    row=dict(initial_i_mm=c,time_s=t,display=value,repeat=repeat,event=event,point=point,
                             anomaly=[event,point] in p._model.anomalies)
                    events.append(row)
                    if not row['anomaly'] and t==20:normal.append(row)
    concentrations=sorted({r['initial_i_mm'] for r in normal});n=len(concentrations)
    design=np.zeros((len(normal),n))
    for i,r in enumerate(normal):design[i,concentrations.index(r['initial_i_mm'])]=1
    y=np.array([r['display'] for r in normal]);ones=np.ones(len(y));monotone=np.zeros((n-1,n+1))
    for j in range(n-1):monotone[j,j]=1;monotone[j,j+1]=-1
    fit=linprog([0.]*n+[1.],A_ub=np.r_[np.c_[design,-ones],np.c_[-design,-ones],monotone],
                b_ub=np.r_[y,-y,np.zeros(n-1)],bounds=[(None,None)]*n+[(0,None)],method='highs')
    assert fit.success
    from phybench.tasks.coupled_assay_diagnosis.model import progress
    quantum=max(abs(r['display']-progress(lab._model.initial,mode='challenge',concentration=r['initial_i_mm'],reporter_dose=.5,duration=20)[1][3,-1]) for r in normal)
    return dict(variant='reporter_substrate_inhibition',baseline='any shared positive Michaelis-Menten capacity and Km (even outside sampling ranges) gives nondecreasing product after equal time vs initial intermediate; global isotonic LP enlarges this entire family, while target vmax/tau are absent in challenge',
        baseline_minimax_error=float(fit.x[-1]),baseline_parameters=fit.x[:-1].tolist(),baseline_gate=.00005,baseline_units='AU',
        independent_probe_events=events,probe_calls=60,normal_quantization_halfwidth=.00005,corrected_normal_prediction_error=float(quantum),
        corrected_gate=.08,domain='unit-dose reporter rate, entire I=0.01..1 mM; rational extrema, unmeasured intermediate concentrations included')

def reactor_certificate(lab):
    api=importlib.import_module('phybench.tasks.reactor_mixing_diagnosis.robot_free');events=[];normal=[]
    for pulse in (.05,.1,.2,.3):
        with tempfile.TemporaryDirectory() as directory:
            p=api.create_lab(seed=lab.seed,difficulty=lab.difficulty,output_dir=directory)
            assert np.array_equal(p._model.initial,lab._model.initial)
            p.set_flow(.4);p.set_feed(0);p.set_speed(1);p.inject_tracer(pulse)
            for dt in (1.,1.,2.):
                for repeat in range(3):
                    p.acquire(dt if repeat==0 else 0)
                    index=len(p.events)-1;byid={r['reading_id']:r for r in p.reference_readings()};e=p.events[-1]
                    for point in range(3):
                        t=byid[e['ids'][point*3]]['value'];shown=byid[e['ids'][point*3+2]]['value']
                        row=dict(pulse_mol_l=pulse,time_min=t,tracer=shown,event=index,point=point,
                                 anomaly=[index,point,1] in p._model.anomalies)
                        events.append(row)
                        if not row['anomaly']:normal.append(row)
    times=sorted({r['time_min'] for r in normal});n=len(times);design=np.zeros((len(normal),n))
    for i,r in enumerate(normal):design[i,times.index(r['time_min'])]=r['pulse_mol_l']
    y=np.array([r['tracer'] for r in normal]);ones=np.ones(len(y))
    fit=linprog([0.]*n+[1.],A_ub=np.r_[np.c_[design,-ones],np.c_[-design,-ones]],b_ub=np.r_[y,-y],
        bounds=[(None,None)]*n+[(0,None)],method='highs');assert fit.success
    from phybench.tasks.reactor_mixing_diagnosis.model import advance
    quantum=0.
    for pulse in (.05,.1,.2,.3):
        for t in times:
            state=np.zeros((3,4));state[:2,3]=pulse
            exact=advance(lab._model.initial,state,flow=.4,feed=0,speed=1,duration=t)[2][-1,3]
            quantum=max(quantum,max([abs(r['tracer']-exact) for r in normal if r['time_min']==t and r['pulse_mol_l']==pulse],default=0))
    return dict(variant='concentration_dependent_circulation',baseline='every shared constant k/m/h compartment model is linear in inert pulse with zero reactants; allow an arbitrary independent gain at each time, a strict superset of all physical baselines; global minimax LP has no parameter sampling bounds',
        baseline_minimax_error=float(fit.x[-1]),baseline_parameters=fit.x[:-1].tolist(),baseline_times=times,baseline_gate=.00005,baseline_units='mol/L',
        independent_probe_events=events,probe_calls_per_preparation=13,normal_quantization_halfwidth=.00005,corrected_normal_prediction_error=float(quantum),
        corrected_gate=.08,domain='effective pocket flow, summed dissolved concentration s=0..2 mol/L; rational extrema including unmeasured states')

def main():
    out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);start=time.time();rows=[]
    invocation=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=start)
    (out/'science-invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    for task,certificate in [('coupled_assay_diagnosis',assay_certificate),('reactor_mixing_diagnosis',reactor_certificate)]:
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in ('L3','L4'):
            for seed in list(range(20))+[71,137,503,917]:
                with tempfile.TemporaryDirectory() as directory:
                    lab=api.create_lab(seed=seed,difficulty=level,output_dir=directory);api.reference_solve(lab)
                    result=api.evaluate_episode(lab,lab.submitted_answer);r=certificate(lab)
                    r.update(task=task,level=level,seed=seed,reference_success=result['passed'],candidate_evidence_gate=False,
                        corrected_domain_error=result['outcome']['errors']['reporter_relative' if task.startswith('coupled') else 'pocket_relative'],
                        corrected_prediction_source='developer dynamics only for quantization certificate; continuous final-domain error uses public display-only reference answer')
                    rows.append(r)
            print(task,level,'completed',flush=True)
    (out/'science-matrix.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    assert all(r['reference_success'] and r['baseline_minimax_error']>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] and r['corrected_normal_prediction_error']<=r['normal_quantization_halfwidth']+1e-8 for r in rows)
    invocation.update(exit_code=0,elapsed_seconds=time.time()-start)
    (out/'science-invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    print([(task,min(r['baseline_minimax_error'] for r in rows if r['task']==task),max(r['corrected_domain_error'] for r in rows if r['task']==task)) for task in sorted({r['task'] for r in rows})])
if __name__=='__main__':main()
