"""Zero-acquisition valid textbook/random answers; no evidence rejection."""
import importlib,json,os,sys,tempfile,time
from pathlib import Path
import numpy as np
from phybench.tasks import get_task
TASKS=('coupled_assay_diagnosis','reactor_mixing_diagnosis')
def main():
    start=time.time();rows=[]
    for j,task in enumerate(TASKS):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in get_task(task).metadata['difficulties']:
            for mode in ('textbook','random'):
                results=[]
                for seed in range(200):
                    rng=np.random.default_rng([seed,j,77125])
                    with tempfile.TemporaryDirectory() as d:
                        lab=api.create_lab(seed=seed,difficulty=level,output_dir=d)
                        if j==0:
                            state,activation,v,t,c,q='healthy','rapid',.006,3.,.05,0.
                            if mode=='random':
                                state=str(rng.choice(['healthy','reduced_capacity','substrate_inhibition']));activation=str(rng.choice(['rapid','slow']))
                                v,t,c,q=float(rng.uniform(.004,.008)),float(rng.uniform(2,50)),float(rng.uniform(.004,.06)),float(rng.uniform(0,15))
                            answer=dict(reporter_state=state,activation=activation,vmax=v,activation_s=t,reporter_rate_coefficients=[.05/c,1/c,q/c])
                        else:
                            fault,k,m,h,alpha='none',1.,.5,.2,0.
                            if mode=='random':
                                fault=str(rng.choice(['none','reagent','mixer','circulation','concentration_dependent_circulation']))
                                k,m,h,alpha=float(rng.uniform(.2,1.2)),float(rng.uniform(.04,.6)),float(rng.uniform(.016,.24)),float(rng.uniform(0,4))
                            answer=dict(fault=fault,reaction_rate=k,mixing_l_min=m,pocket_resistance_coefficients=[1/h,alpha/h])
                        assert lab.submit(**answer)['success'];r=api.evaluate_episode(lab,lab.submitted_answer);assert r['valid']
                        results.append(dict(seed=seed,passed=r['passed'],scientific=r['outcome']['scientific_result_correct']))
                rows.append(dict(task=task,level=level,mode=mode,denominator=200,successes=sum(r['passed'] for r in results),policy='blind no measurements/no repair; paired levels share the same guess; accidentally correct results are accepted',results=results))
                print(task,level,mode,rows[-1]['successes'],'/200',flush=True)
    out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);(out/'guessing.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    (out/'guessing-invocation.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,elapsed_seconds=time.time()-start,exit_code=0),indent=2),encoding='utf8')
if __name__=='__main__':main()
