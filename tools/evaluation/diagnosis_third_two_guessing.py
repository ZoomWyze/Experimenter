"""Valid zero-measurement textbook/random submissions; correct guesses may pass."""
import importlib,json,os,random,tempfile,time,sys
from pathlib import Path
from phybench.tasks import get_task
def main():
    rows=[];rng=random.Random(112402);start=time.time()
    for task in ('ph_meter_fault','rc_circuit_fault'):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in get_task(task).metadata['difficulties']:
            for mode in ('textbook','random'):
                results=[]
                for seed in range(200):
                    with tempfile.TemporaryDirectory() as d:
                        lab=api.create_lab(seed=seed,difficulty=level,output_dir=d)
                        if task=='ph_meter_fault':
                            a=dict(fault_type='none',response_coefficients=[7.,1.,0.],corrected_sample_ph=7.)
                            if mode=='random':
                                a=dict(fault_type=rng.choice(['none','offset','slope','offset_and_slope','nonlinear_response']),
                                       response_coefficients=[rng.uniform(6.,8.),rng.uniform(.7,1.3),rng.uniform(-.04,.04)],
                                       corrected_sample_ph=rng.uniform(4.,10.))
                        else:
                            a=dict(fault_type='none',resistance_ohm=lab._model.nominal_r,capacitance_uf=1000.,sensor_offset_v=0.,contact_resistance_ohm=0.,leak_current_coefficients=[.01,0.])
                            if mode=='random':
                                a=dict(fault_type=rng.choice(['none','resistor_drift','capacitance_loss','capacitor_leakage','sensor_offset','poor_contact','nonlinear_leakage']),
                                       resistance_ohm=rng.uniform(8000,20000),capacitance_uf=rng.uniform(400,1100),
                                       sensor_offset_v=rng.uniform(-.1,.1),contact_resistance_ohm=rng.uniform(0,4000),
                                       leak_current_coefficients=[rng.uniform(0,15),rng.uniform(0,3)])
                        assert lab.submit(**a)['success']
                        r=api.evaluate_episode(lab,lab.submitted_answer);assert r['valid']
                        results.append(dict(seed=seed,passed=r['passed'],scientific=r['outcome']['scientific_result_correct']))
                rows.append(dict(task=task,level=level,mode=mode,denominator=200,successes=sum(r['passed'] for r in results),
                                 policy='no measurements or repairs; no evidence rejection; accidentally correct answers accepted',results=results))
                print(task,level,mode,rows[-1]['successes'],'/ 200',flush=True)
    out=Path(os.environ.get('DIAGNOSIS_AUDIT_OUTPUT','runs/experiment-audit-20261124-diagnosis-third-two'))
    (out/'guessing.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    (out/'guessing-invocation.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,elapsed_seconds=time.time()-start,exit_code=0),indent=2),encoding='utf8')
if __name__=='__main__':main()
