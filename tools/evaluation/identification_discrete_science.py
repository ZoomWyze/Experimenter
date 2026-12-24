"""Finite alternative-model checks for overlapping NMR and ion analysis.

These are developer design checks, not evidence or path requirements for agents.
NMR relaxes mixture weights to unrestricted coefficients summing to one, making
its RMS residual a lower bound for every legal mixture in that topology.
"""
import argparse
import itertools
import json
import sys
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]


def pairings(items):
    if not items:
        yield []
        return
    first,*tail=items
    for other in tail:
        for rest in pairings([x for x in tail if x!=other]):
            yield [(first,other),*rest]


def nmr_dictionary(seed):
    from phybench.tasks.nmr_mixture_identification import model as m
    model=m.NmrModel(seed,'L3');controls=[(a,t) for a in range(6) for t in (.023,.061,.113)]
    groups=list(itertools.combinations(range(6),4));dictionary={}
    for group in groups:
        vectors=[]
        for tree in m.TREES:
            values=[]
            for anchor,time in controls:
                row=np.zeros(6)
                if anchor in group:row[list(group)]=m.transfer(tree,time,group)[:,group.index(anchor)]*1000
                values.extend(row)
            vectors.append(values)
        dictionary[group]=np.asarray(vectors)
    y=np.concatenate([model.signal(a,t,0,-1) for a,t in controls])
    indices=np.array(list(itertools.product(range(16),repeat=3)))
    truth_groups=tuple(map(tuple,model.groups));truth_trees=tuple(m.TREES.index(e) for e in model.edges)
    best=float('inf');best_model=None;count=0
    for pairs in pairings(list(range(6))):
        candidate_groups=tuple(sorted(tuple(i for i in range(6) if i not in pair) for pair in pairs))
        a,b,c=[dictionary[g][indices[:,j]] for j,g in enumerate(candidate_groups)]
        x=a-c;z=b-c;v=y-c
        xx=np.sum(x*x,axis=1);zz=np.sum(z*z,axis=1);xz=np.sum(x*z,axis=1)
        xv=np.sum(x*v,axis=1);zv=np.sum(z*v,axis=1);det=xx*zz-xz*xz
        if np.any(det<=0):raise RuntimeError('rank-deficient alternative mixture requires an SVD solve')
        f0=(xv*zz-zv*xz)/det;f1=(zv*xx-xv*xz)/det
        error=v-f0[:,None]*x-f1[:,None]*z
        rms=np.sqrt(np.mean(error**2,axis=1))
        if candidate_groups==truth_groups:
            same=np.all(indices==truth_trees,axis=1);rms[same]=float('inf')
        k=int(np.argmin(rms));count+=len(indices)
        if rms[k]<best:
            best=float(rms[k]);best_model=dict(groups=candidate_groups,trees=indices[k].tolist(),
                unrestricted_weights=[float(f0[k]),float(f1[k]),float(1-f0[k]-f1[k])])
    return dict(task='nmr_mixture_identification',seed=seed,topologies_enumerated=count,
        alternative_topologies=count-1,controls=controls,b_value=0,recovery_s=-1,
        minimum_wrong_topology_unrestricted_rms=best,display_step=.1,
        excluded_all_wrong_topologies=best>.1,nearest_alternative=best_model,
        method='Exhaustive 15 group partitions x 16^3 trees; exact two-coefficient LS, unrestricted signed weights with sum=1. Component and edge permutations canonicalized. RMS >0.1 rules out shared rounded bins at 0.1-a.u. resolution.',
        limitations='Finite calibrated tree dictionary only; not a molecular-identity or arbitrary Hamiltonian uniqueness claim.')






def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--seeds',nargs='+',type=int,default=[7,23,61]);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'command.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,seeds=a.seeds),indent=2)+'\n',encoding='utf8')
    rows=[]
    for seed in a.seeds:
        rows.append(nmr_dictionary(seed));print('NMR',seed,rows[-1]['minimum_wrong_topology_unrestricted_rms'],flush=True)
    (a.output/'matrix.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    failed=sum(not r.get('all_distinguished',r.get('excluded_all_wrong_topologies',False)) for r in rows)
    (a.output/'exit.json').write_text(json.dumps(dict(rows=len(rows),failed=failed,exit_code=int(bool(failed))),indent=2)+'\n',encoding='utf8')
    print('NMR designs',len(rows),'failed',failed)
    return int(bool(failed))


if __name__=='__main__':raise SystemExit(main())
