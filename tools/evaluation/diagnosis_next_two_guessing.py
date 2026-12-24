"""Valid zero-measurement textbook/random submissions; correct guesses may pass."""
import importlib,json,os,random,tempfile,time,sys
from pathlib import Path
from phybench.tasks import get_task
def main():
    rows=[];rng=random.Random(112402);start=time.time()
    for task in ('gas_seal_diagnosis','venturi_meter_fault_diagnosis'):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in get_task(task).metadata['difficulties']:
            for mode in ('textbook','random'):
                results=[]
                for seed in range(200):
                    with tempfile.TemporaryDirectory() as d:
                        lab=api.create_lab(seed=seed,difficulty=level,output_dir=d)
                        if task=='gas_seal_diagnosis':
                            n=.009 if mode=='textbook' else rng.uniform(.008,.010)
                            k=0. if mode=='textbook' else rng.uniform(1e-10,3e-10)
                            a=dict(initial_gas_amount_mol=n,initial_seal_status='sealed' if not k else 'leaking',
                                   leak_conductance_coefficients=[k,0. if mode=='textbook' else k*rng.uniform(0,3)],final_seal_status='sealed')
                        else:
                            a=dict(fault='normal' if mode=='textbook' else rng.choice(['normal','zero_offset','slow_line','nonlinear_line']),
                                   a_pa_per_l_min=100. if mode=='textbook' else rng.uniform(80,120),
                                   b_pa_per_l_min_squared=700. if mode=='textbook' else rng.uniform(600,800),
                                   initial_tau_s=.75 if mode=='textbook' else rng.uniform(.5,15),
                                   channel_coefficients=[0.,3500.,0.,0.] if mode=='textbook' else [rng.uniform(-250,250),3500.,rng.uniform(-400,400),rng.uniform(-400,400)])
                        assert lab.submit(**a)['success']
                        r=api.evaluate_episode(lab,lab.submitted_answer);assert r['valid']
                        results.append(dict(seed=seed,passed=r['passed'],scientific=r['outcome']['scientific_result_correct']))
                rows.append(dict(task=task,level=level,mode=mode,denominator=200,successes=sum(r['passed'] for r in results),
                                 policy='no measurements or repairs; no evidence rejection; accidentally correct answers accepted',results=results))
                print(task,level,mode,rows[-1]['successes'],'/ 200',flush=True)
    out=Path(os.environ.get('DIAGNOSIS_AUDIT_OUTPUT','runs/experiment-audit-20261124-diagnosis-next-two'))
    (out/'guessing.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    (out/'guessing-invocation.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,elapsed_seconds=time.time()-start,exit_code=0),indent=2),encoding='utf8')
if __name__=='__main__':main()
