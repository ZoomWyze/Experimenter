"""Development contract matrix; visual factory is a display oracle, never RTX."""
import argparse
import importlib
import json
from pathlib import Path
from six_audit_artifacts import run_episode, summary, write

TASKS=('buffer_prep','spectral_mixture_prep','gravity','refraction','ph_meter_fault','rc_circuit_fault')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seeds',type=int,default=20)
    args=parser.parse_args()
    if not 1<=args.seeds<=1000:parser.error('development seeds only: 1..1000')
    args.output.mkdir(parents=True,exist_ok=False)
    rows=[]
    for task in TASKS:
        api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
        for level in ('L1','L2','L3'):
            for track in ('numeric','privileged_visual'):
                factory=api.create_lab if track=='numeric' else api.create_visual_lab
                for seed in range(args.seeds):
                    row=run_episode(args.output,task,level,track,seed)
                    rows.append(row)
        subset=[r for r in rows if r['task']==task]
        failures=[{k:r.get(k) for k in ('level','track','seed','failed_gates','error')} for r in subset if not r['passed']]
        print(task,sum(r['passed'] for r in subset),'/',len(subset),failures,flush=True)
        write(args.output/'summary.json',summary(rows))
    return 0 if all(r['passed'] for r in rows) else 1

if __name__=='__main__':raise SystemExit(main())
