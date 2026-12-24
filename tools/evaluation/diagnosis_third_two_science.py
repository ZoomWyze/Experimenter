"""Developer family exclusion certificates, separate from candidate acceptance."""
import importlib,json,os,tempfile,time,sys
from pathlib import Path
import numpy as np
from scipy.optimize import linprog

def affine_fit(x,y):
    d=np.column_stack([np.ones(len(x)),x]);ones=np.ones(len(x))
    fit=linprog([0.,0.,1.],A_ub=np.r_[np.c_[d,-ones],np.c_[-d,-ones]],b_ub=np.r_[y,-y],
                bounds=[(None,None),(None,None),(0,None)],method='highs')
    assert fit.success,fit.message
    return float(fit.x[2]),fit.x[:2].tolist()

def ph_certificate(lab):
    api=importlib.import_module('phybench.tasks.ph_meter_fault.robot_free');m=lab._model
    rows=[];events=[]
    with tempfile.TemporaryDirectory() as d:
        probe=api.create_lab(seed=lab.seed,difficulty=lab.difficulty,output_dir=d)
        for solution in ('buffer_4','buffer_7','buffer_10'):
            for _ in range(9):
                assert probe.measure(solution)['success'];i=len(probe.measurements)-1
                row=dict(solution=solution,true_ph=m.true_ph(solution),display=probe.measurements[-1]['ph_display'],
                         event=i,anomaly=i in probe._model.anomalies)
                events.append(row)
                if not row['anomaly']:rows.append(row)
    error,params=affine_fit(np.array([r['true_ph'] for r in rows]),np.array([r['display'] for r in rows]))
    quantum=max(abs(r['display']-m.response(r['true_ph'])) for r in rows)
    return dict(variant='positive_curvature' if m.curvature>0 else 'negative_curvature',
                baseline='arbitrary shared affine intercept and slope; no sampled parameter bounds imposed',
                baseline_minimax_error=error,baseline_parameters=params,baseline_gate=.005,baseline_units='pH',
                independent_probe_events=events,probe_calls=27,corrected_normal_prediction_error=quantum,
                normal_quantization_halfwidth=.005,domain='entire true pH=4..10; analytic extrema including unseen pH',
                corrected_gate=.03)

def rc_certificate(lab):
    api=importlib.import_module('phybench.tasks.rc_circuit_fault.robot_free');m=lab._model
    rows=[];events=[]
    for source in (1.,1.7,2.5,3.4,4.2,5.):
        with tempfile.TemporaryDirectory() as d:
            p=api.create_lab(seed=lab.seed,difficulty=lab.difficulty,output_dir=d)
            assert p._model.initial==m.initial
            p.reset_capacitor();p.select_resistor('reference');p.set_source(source);p.start_cycle('charge')
            for i in range(3):
                p.wait(120 if i==0 else 0);r=p.records[-1];event=p._model.display_index-1
                row=dict(source_setting=source,exact_supply=source*m.source_gain,supply_display=r['supply_v'],
                         elapsed_s=r['elapsed_s'],display=r['capacitor_v'],true_voltage=p.voltage,
                         event=event,anomaly=event in p._model.anomalies)
                events.append(row)
                if not row['anomaly']:rows.append(row)
    y=np.array([r['display'] for r in rows])
    error,params=affine_fit(np.array([r['exact_supply'] for r in rows]),y)
    shown_error,_=affine_fit(np.array([r['supply_display'] for r in rows]),y)
    quantum=max(abs(r['display']-r['true_voltage']) for r in rows)
    return dict(variant='nonlinear_leakage',q_ua_per_v2=m.initial['leak_current_coefficients'][1],
                baseline='independent V(0)=0 preparations, reference R and identical t=120s: every shared constant-RC model, arbitrary C/G/source gain/zero, is affine in supply; no tau or parameter sampling bound imposed',
                baseline_minimax_error=error,baseline_parameters=params,display_supply_minimax_error=shown_error,
                baseline_gate=.0005,baseline_units='V',independent_probe_events=events,probe_calls_per_preparation=7,
                corrected_normal_prediction_error=quantum,normal_quantization_halfwidth=.0005,
                domain='entire capacitor V=0..4 V leakage current; analytic extrema including unseen voltages',corrected_gate=.5)

def main():
    start=time.time();out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);rows=[]
    invocation=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,started_unix=start)
    (out/'science-invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    for task,certificate in [('ph_meter_fault',ph_certificate),('rc_circuit_fault',rc_certificate)]:
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in ('L3','L4'):
            for seed in list(range(20))+[71,137,503,917]:
                with tempfile.TemporaryDirectory() as d:
                    lab=api.create_lab(seed=seed,difficulty=level,output_dir=d);api.reference_solve(lab)
                    result=api.evaluate_episode(lab,lab.submitted_answer)
                    row=certificate(lab);row.update(task=task,level=level,seed=seed,reference_success=result['passed'],
                        corrected_domain_error=result['outcome']['errors']['response_ph' if task=='ph_meter_fault' else 'leakage_ua'],
                        corrected_prediction_source='developer original dynamics used only for quantization certificate; final entire-domain error uses display-only reference answer',
                        candidate_process_gate=False)
                    rows.append(row)
            print(task,level,'completed',flush=True)
    (out/'science-matrix.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    assert all(r['baseline_minimax_error']>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] and
               r['corrected_normal_prediction_error']<=r['normal_quantization_halfwidth']+1e-8 and r['reference_success'] for r in rows)
    assert len({r['variant'] for r in rows if r['task']=='ph_meter_fault'})==2
    invocation.update(exit_code=0,elapsed_seconds=time.time()-start)
    (out/'science-invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    for task in ('ph_meter_fault','rc_circuit_fault'):
        group=[r for r in rows if r['task']==task]
        print(task,'minimum baseline',min(r['baseline_minimax_error'] for r in group),'max corrected',max(r['corrected_domain_error'] for r in group),flush=True)
if __name__=='__main__':main()
