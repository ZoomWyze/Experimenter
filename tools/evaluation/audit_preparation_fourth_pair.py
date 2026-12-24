"""Local CPU audit: actual-product references and public-display science refits.

No model calls, rendering or GPU. Development seeds only. Visual runs use the
privileged display oracle and must never be reported as actual image reading.
"""
import argparse
from collections import Counter
import importlib
import json
from pathlib import Path
import sys
import tempfile
import time
import numpy as np
from scipy.optimize import linprog, least_squares

TASKS=('isopentyl_acetate_prep','recrystallization_prep')
LEVELS=('L1','L2','L3','L4')

def call(lab,name,*args,**kw):
    r=getattr(lab,name)(*args,**kw)
    if not r['success']:raise RuntimeError((name,r))
    return r['observation']

def median_read(lab,operation,arguments,instrument):
    values=[]
    for _ in range(3):
        operation(**arguments)
        values.append(next(r['value'] for r in reversed(lab.reference_readings()) if r['instrument']==instrument))
    return float(np.median(values))

def minimax(x,y):
    x,y=np.asarray(x),np.asarray(y)
    fit=linprog(np.r_[np.zeros(x.shape[1]),1.],
        A_ub=np.r_[np.c_[x,-np.ones(len(x))],np.c_[-x,-np.ones(len(x))]],
        b_ub=np.r_[y,-y],bounds=[(None,None)]*x.shape[1]+[(0,None)],method='highs')
    assert fit.success,fit.message
    return float(fit.x[-1])

def crystal_science(m,seed,level,tmp):
    rows=[]
    for solvent in ('methanol','toluene'):
        lab=m.create_lab(seed=seed,difficulty=level,output_dir=tmp)
        p=call(lab,'prepare_probe',solvent=solvent)['probe_id']
        def sample(t):
            call(lab,'set_probe_temperature',probe_id=p,temperature_c=t)
            values=[]
            for _ in range(3):
                s=call(lab,'take_saturated_sample',probe_id=p)['residue_id']
                call(lab,'evaporate_sample',residue_id=s);call(lab,'weigh_sample',residue_id=s)
                values.append(lab.reference_readings()[-1]['value'])
            return values
        train=np.array([20.,30.,40.,50.,60.]);held=np.array([25.,37.,52.,57.])
        values=np.array([sample(t) for t in train]);y=np.median(values,axis=1)
        dt=train-20;design=np.c_[np.ones(len(dt)),dt]
        residual=minimax(design,np.log(y))
        initial=np.polyfit(dt/40,np.log(y),2)
        fit=least_squares(lambda p:np.exp(np.polyval(p,dt/40))-y,initial,
                          xtol=1e-14,ftol=1e-14,gtol=1e-14)
        coeff=fit.x/np.array([1600.,40.,1.])
        actual=np.array([sample(t) for t in held]);observed=np.median(actual,axis=1)
        predicted=np.exp(np.polyval(coeff,held-20))
        error=float(np.max(abs(predicted-observed)))
        rows.append(dict(solvent=solvent,train_temperatures=train.tolist(),training_displays=values.tolist(),
                         baseline_best_max_log_residual=residual,baseline_log_envelope=.0021,
                         baseline_rejected=residual>.0021,corrected_coefficients=coeff.tolist(),
                         held_temperatures=held.tolist(),held_displays=actual.tolist(),predicted=predicted.tolist(),
                         corrected_max_error_g_ml=error,corrected_tolerance_g_ml=.0001,corrected_passed=error<=.0001,calls=lab._calls))
    return dict(task=TASKS[1],seed=seed,level=level,variants=rows,calls=lab._calls,
                passed=all(r['baseline_rejected'] and r['corrected_passed'] for r in rows),
                scope='developer identifiability sweep; separate specimens, not an agent workflow or success gate')

def ester_science(m,seed,level,tmp):
    from phybench.tasks.isopentyl_acetate_prep.model import MW
    lab=m.create_lab(seed=seed,difficulty=level,output_dir=tmp)
    def assay(batch,repeat=True):
        values=[]
        for _ in range(3 if repeat else 1):
            sid=call(lab,'take_sample',batch_id=batch)['sample_id'];call(lab,'assay',sample_id=sid)
            values.append([r['value'] for r in lab.reference_readings()[-4:]])
        return np.median(values,axis=0),values
    zero,_=assay('blank',False);standard,_=assay('standard',False)
    gains=(standard[:2]-zero[:2])/np.array([80.,20.])
    def decode(a):
        ester,alcohol=(a[:2]-zero[:2])/gains/100
        water=a[3]/100
        remaining=1-ester-alcohol-water
        cat=(a[2]/56105.6-remaining/MW[0])/(2/MW[4]-1/MW[0])
        acid=remaining-cat
        n=np.array([acid/MW[0],alcohol/MW[1],ester/MW[2],water/MW[3]])
        A,B,E,W=n
        return (A+E)/(B+E),E*W/(A*B)
    rows=[]
    for dose in (.006,.018,.030):
        pilot=call(lab,'aliquot',mass_g=1.)['batch_id'];call(lab,'add_acid',batch_id=pilot,moles=dose)
        call(lab,'react',batch_id=pilot,minutes=90)
        first,raw90=assay(pilot)
        call(lab,'react',batch_id=pilot,minutes=30)
        last,raw120=assay(pilot)
        q,Q=decode(last)
        rows.append(dict(dose_mol=dose,q=q,Q=Q,raw90=raw90,raw120=raw120,
                         plateau_max_channel_change=float(np.max(abs(first-last)))))
    # Any shared K, with no prior bounds, has minimax residual half the Q range.
    # The 90/120-min independent endpoints establish a plateau to display precision.
    qs=np.array([r['q'] for r in rows]);Qs=np.array([r['Q'] for r in rows])
    baseline=float(np.ptp(Qs)/2)
    coefficients=np.polyfit(qs[[0,2]],1/Qs[[0,2]],1)
    predicted=float(1/np.polyval(coefficients,qs[1]))
    error=abs(predicted-Qs[1])
    return dict(task=TASKS[0],seed=seed,level=level,conditions=rows,calibration=dict(blank=zero.tolist(),standard=standard.tolist()),
                baseline_best_max_Q_residual=baseline,baseline_Q_envelope=.003,baseline_rejected=baseline>.003,
                corrected_inverse_Q_coefficients=coefficients.tolist(),held_dose_mol=.018,held_prediction=predicted,
                corrected_max_Q_error=error,corrected_tolerance_Q=.003,corrected_passed=error<=.003,
                plateau_passed=all(r['plateau_max_channel_change']<=.03 for r in rows),calls=lab._calls,
                passed=baseline>.003 and error<=.003 and all(r['plateau_max_channel_change']<=.03 for r in rows))

def run(args):
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    invocation=dict(argv=sys.orig_argv,cwd=str(Path.cwd()),python=sys.version,mode=args.mode,seed_start=args.seed_start,seeds=args.seeds)
    (out/'invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    rows=[];start=time.monotonic()
    with tempfile.TemporaryDirectory() as tmp, (out/'rows.jsonl').open('w',encoding='utf8') as log:
        for task in TASKS:
            m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            levels=LEVELS if args.mode=='reference' else ('L3','L4')
            for level in levels:
                tracks=('numeric','display-oracle') if args.mode=='reference' else ('numeric-displays',)
                for track in tracks:
                    for seed in range(args.seed_start,args.seed_start+args.seeds):
                        try:
                            if args.mode=='reference':
                                lab=(m.create_lab if track=='numeric' else m.create_visual_lab)(seed=seed,difficulty=level,output_dir=tmp)
                                m.reference_solve(lab);r=m.evaluate_episode(lab,lab.submitted_answer)
                                row=dict(task=task,version='3.0',level=level,track=track,seed=seed,passed=r['passed'],
                                         scientific=r['outcome']['scientific_result_correct'],valid=r['valid'],
                                         budget=r['outcome']['budget_compliant'],calls=lab._calls,
                                         failed=r['failed_gates'],details=r['details'],infra_error=None)
                            else:
                                row=(ester_science if task==TASKS[0] else crystal_science)(m,seed,level,tmp)
                        except Exception as e:
                            row=dict(task=task,level=level,track=track,seed=seed,passed=False,error=repr(e))
                        rows.append(row);log.write(json.dumps(row,default=lambda v:v.item())+'\n');log.flush()
                    subset=rows[-args.seeds:]
                    print(task,level,track,sum(r['passed'] for r in subset),'/',len(subset),flush=True)
    summary=dict(**invocation,elapsed_seconds=time.monotonic()-start,total=len(rows),passed=sum(r['passed'] for r in rows),
                 failures=[r for r in rows if not r['passed']])
    (out/'summary.json').write_text(json.dumps(summary,indent=2,default=lambda v:v.item()),encoding='utf8')
    print(json.dumps({k:summary[k] for k in ('total','passed','elapsed_seconds')}),flush=True)
    return 0 if summary['passed']==summary['total'] else 1

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=('reference','science'),required=True)
    p.add_argument('--output',required=True);p.add_argument('--seeds',type=int,default=100);p.add_argument('--seed-start',type=int,default=0)
    args=p.parse_args();assert 0<=args.seed_start<1000 and args.seed_start+args.seeds<=1000
    raise SystemExit(run(args))
