"""Supplement: propagate correlated parameter errors into actual result gates.

Uses the frozen source selected by verify.py. Sampled functional envelopes and
local linearization are explicitly not continuous/global certification.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from tools.evaluation.diagnosis_deep_five import cases, _precision_map, write
from phybench.tasks import BUILTIN_TASKS


def gradients(task, p, family, parameters, names):
    pars=dict(zip(names,parameters));size=len(names);rows=[]
    def put(label,values,limit):
        gradient=np.array([values.get(name,0.) for name in names],dtype=float)/limit
        rows.append((label,gradient))
    if task=='calorimeter_fault_diagnosis':
        for label,rel in [('cup',.10),('tau',.15),('solid',.10)]:put(label,{label:1},rel*pars[label])
        for x in np.linspace(0,20,257):put('heat_loss',dict(loss=x,quadratic=x*x),.20)
    elif task=='coupled_assay_diagnosis':
        put('vmax',dict(vmax=1),.08*pars['vmax']);put('tau',dict(tau=1),max(.15,.08*pars['tau']))
        for x in np.linspace(.01,1,257):
            put('reporter_rate',dict(capacity=1/pars['capacity'],inhibition=-x*x/(.05+x+pars['inhibition']*x*x)),.08)
    elif task=='fruit_amino_acid_diagnosis':
        put('native',dict(native=1),.05*pars['native']);put('extraction',dict(extraction=1),.01);put('retention',dict(retention=1),.015)
        for x in np.linspace(0,.2,257):
            denominator=1+pars['beta']*x+pars['gamma']*x*x
            put('matrix_response',dict(beta=-x/denominator,gamma=-x*x/denominator),.08)
    elif task=='rc_circuit_fault':
        put('resistance',dict(resistance=1),.03*pars['resistance']);put('capacitance',dict(capacitance=1),.05*pars['capacitance'])
        put('offset',dict(offset=1),.005);put('contact',dict(contact=1),150.)
        for x in np.linspace(0,4,257):put('leakage_current',dict(conductance=x,quadratic=x*x),.5)
    elif task=='reactor_mixing_diagnosis':
        put('reaction',dict(reaction=1),.08*pars['reaction']);put('mixing',dict(mixing=1),.10*pars['mixing'])
        for x in np.linspace(0,2,257):put('pocket_flow',dict(pocket=1/pars['pocket'],alpha=-x/(1+pars.get('alpha',0.)*x)),.08)
    return rows


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True,type=Path);args=parser.parse_args()
    out=args.output;out.mkdir(parents=True,exist_ok=False);start=time.time();rows=[]
    command=dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,
                 method='local joint inverse, propagated into scalar and sampled-function result gates with parameter correlations retained',
                 functional_grid_points=257,global_guarantee=False,started_unix=start,source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    write(out/'command.json',command)
    for task in BUILTIN_TASKS.values():
        if task.metadata.get('task_type')!='diagnosis':continue
        for index,case in enumerate(cases(task.id)):
            setup=_precision_map(task.id,case)
            if setup is None:break
            response,pars,scales,half,names=setup;pars=np.array(pars);scales=np.array(scales);base=response(pars);columns=[]
            for j,scale in enumerate(scales):
                step=scale*1e-4;plus=pars.copy();minus=pars.copy();plus[j]+=step;minus[j]-=step
                boundary=pars[j]==0 and names[j]!='offset'
                derivative=(response(plus)-base)/(step/scale) if boundary else (response(plus)-response(minus))/(2*step/scale)
                columns.append(derivative/half)
            inverse=scales[:,None]*np.linalg.pinv(np.array(columns).T)
            fractions={}
            for label,gradient in gradients(task.id,case['parameters'],case['family'],pars,names):
                bound=float(sum(abs(gradient@inverse)))
                fractions[label]=max(fractions.get(label,0.),bound)
            rows.append(dict(task=task.id,case=index,family=case['family'],parameters=case['parameters'],
                             linearized_result_gate_fractions=fractions,
                             passed=all(v<1 for v in fractions.values()),global_guarantee=False))
        if setup is not None:
            write(out/'matrix.json',rows);print(task.id,'result precision complete',flush=True)
    failures=[r for r in rows if not r['passed']]
    command.update(exit_code=int(bool(failures)),elapsed_seconds=time.time()-start,rows=len(rows),above_gate_envelopes=len(failures))
    write(out/'command.json',command)
    print('rows',len(rows),'envelopes above gate',len(failures),flush=True)
    return command['exit_code']


if __name__=='__main__':raise SystemExit(main())
