"""CPU references and independently held-out public-display chemistry checks."""
import argparse
import importlib
import json
from pathlib import Path
import sys
import tempfile
import time
import numpy as np
from scipy.optimize import least_squares,linprog,lsq_linear

TASKS=('buffer_prep',)
LEVELS=('L1','L2','L3','L4')

def call(lab,name,**kwargs):
    result=getattr(lab,name)(**kwargs)
    if not result['success']:raise RuntimeError((name,result))
    return result['observation']

def buffer_collect(lab,volumes):
    call(lab,'prepare_beaker');last=0.;rows=[]
    for volume in volumes:
        obs=call(lab,'add_titrant',volume_ml=float(volume-last));last=volume
        values=[obs['ph']]
        for _ in range(2):values.append(call(lab,'settle')['ph'])
        rows.append(dict(volume_ml=volume,displays=values,ph=float(np.median(values))))
    return rows

def buffer_baseline_radius(volumes,ph):
    # Exact interval feasibility for a RELAXATION of every monoprotic model,
    # allowing arbitrary acid amount, initial salt and pKa. q=(A-S*h)/(K+h).
    # Constraints are linear in A,S,K at each pH interval endpoint. Even this
    # larger rational family cannot explain a data set when the LP is infeasible.
    v=np.asarray(volumes)/1000;ph=np.asarray(ph)
    def feasible(radius):
        matrix=[];bound=[]
        for p,volume in zip(ph,v):
            for sign,endpoint in ((1,p-radius),(-1,p+radius)):
                h=10.**-endpoint
                q=(.1*volume-(1e-14/h-h)*(.05+volume))/.0025
                hs=h/1e-5
                matrix.append([sign,-sign*hs,-sign*q]);bound.append(sign*q*hs)
        r=linprog([0.,0.,0.],A_ub=matrix,b_ub=bound,
                  bounds=[(None,None),(None,None),(0,None)],method='highs',
                  options={'primal_feasibility_tolerance':1e-9,'dual_feasibility_tolerance':1e-9})
        if r.status not in (0,2):raise RuntimeError(r.message)
        return r.success
    low,high=0.,2.
    assert feasible(high)
    for _ in range(32):
        mid=(low+high)/2
        if feasible(mid):high=mid
        else:low=mid
    return dict(lower_bound_ph=low,upper_bound_ph=high,normal_rounding_bound_ph=.005,
                rejected_at_normal_precision=not feasible(.005),
                scope='global interval LP over enlarged monoprotic rational family')

def buffer_science(m,seed,level,tmp):
    from phybench.tasks.buffer_prep.model import acid_volume
    lab=m.create_lab(seed=seed,difficulty=level,output_dir=tmp)
    train=buffer_collect(lab,[1.,3.,5.,7.,9.,11.,13.,15.,17.,19.,21.,23.])
    p=np.array([r['ph'] for r in train]);v=np.array([r['volume_ml'] for r in train])
    baseline=buffer_baseline_radius(v,p)
    # Fit two monoprotic species from the public curve; no hidden pKas/amounts.
    derivative=(acid_volume(p+.005,[.00125,.00125],[4.76,6.15])-
                acid_volume(p-.005,[.00125,.00125],[4.76,6.15]))/.01
    def residual(x):return (acid_volume(p,x[:2],x[2:])-v)/np.maximum(derivative,.1)
    fit=least_squares(residual,[.00125,.00125,4.5,6.5],
                      bounds=([1e-6,1e-6,0.,0.],[.1,.1,14.,14.]),
                      x_scale=[.001,.001,1.,1.],xtol=1e-12,ftol=1e-12,gtol=1e-12)
    held=buffer_collect(lab,[2.,6.,10.,14.,18.,22.])
    predictions=[]
    for row in held:
        low,high=0.,14.
        for _ in range(48):
            mid=(low+high)/2
            if acid_volume(mid,fit.x[:2],fit.x[2:])<row['volume_ml']:low=mid
            else:high=mid
        predictions.append((low+high)/2)
    error=float(max(abs(a-r['ph']) for a,r in zip(predictions,held)))
    return dict(task=TASKS[0],seed=seed,level=level,train=train,baseline=baseline,
                corrected_parameters=fit.x.tolist(),held=held,predictions=predictions,
                corrected_max_ph_error=error,corrected_tolerance_ph=.01,
                calls=len([r for r in lab.transcript if r['type']=='tool_call']),
                passed=baseline['rejected_at_normal_precision'] and error<=.01)



def run(args):
    out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    invocation=dict(argv=sys.orig_argv,cwd=str(Path.cwd()),python=sys.version,mode=args.mode,seed_start=args.seed_start,seeds=args.seeds)
    (out/'invocation.json').write_text(json.dumps(invocation,indent=2),encoding='utf8')
    rows=[];start=time.monotonic()
    with tempfile.TemporaryDirectory() as tmp,(out/'rows.jsonl').open('w',encoding='utf8') as log:
        for task in TASKS:
            m=importlib.import_module('phybench.tasks.'+task+'.robot_free')
            for level in LEVELS if args.mode=='reference' else ('L3','L4'):
                for track in ('numeric','display-oracle') if args.mode=='reference' else ('numeric-displays',):
                    for seed in range(args.seed_start,args.seed_start+args.seeds):
                        try:
                            if args.mode=='reference':
                                lab=(m.create_lab if track=='numeric' else m.create_visual_lab)(seed=seed,difficulty=level,output_dir=tmp)
                                m.reference_solve(lab);r=m.evaluate_episode(lab,lab.submitted_answer)
                                row=dict(task=task,version=r['version'],level=level,track=track,seed=seed,passed=r['passed'],
                                         scientific=r['outcome']['scientific_result_correct'],valid=r['valid'],budget=r['outcome']['budget_compliant'],
                                         calls=r['diagnostics']['tool_requests'],failed=r['failed_gates'],details=r['details'],infra_error=None)
                            else:row=buffer_science(m,seed,level,tmp)
                        except Exception as e:row=dict(task=task,level=level,track=track,seed=seed,passed=False,error=repr(e))
                        rows.append(row);log.write(json.dumps(row)+'\n');log.flush()
                    subset=rows[-args.seeds:];print(task,level,track,sum(r['passed'] for r in subset),'/',len(subset),flush=True)
    summary=dict(**invocation,elapsed_seconds=time.monotonic()-start,total=len(rows),passed=sum(r['passed'] for r in rows),failures=[r for r in rows if not r['passed']])
    (out/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
    print(json.dumps({k:summary[k] for k in ('total','passed','elapsed_seconds')}),flush=True)
    return 0 if summary['passed']==summary['total'] else 1

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=('reference','science'),required=True)
    p.add_argument('--output',required=True);p.add_argument('--seeds',type=int,default=100);p.add_argument('--seed-start',type=int,default=0)
    args=p.parse_args();assert 0<=args.seed_start<1000 and args.seed_start+args.seeds<=1000
    raise SystemExit(run(args))

