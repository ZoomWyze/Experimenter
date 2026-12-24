"""Blind valid textbook/random final answers; correct guesses are allowed."""
import importlib,json,os,sys,tempfile,time
from pathlib import Path
import numpy as np
from phybench.tasks import get_task
TASKS=('calorimeter_fault_diagnosis','opamp_distortion_diagnosis')
def main():
    start=time.time();rows=[]
    for index,task in enumerate(TASKS):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in get_task(task).metadata['difficulties']:
            for mode in ('textbook','random'):
                results=[]
                for seed in range(200):
                    rng=np.random.default_rng([seed,77124,index])
                    with tempfile.TemporaryDirectory() as d:
                        lab=api.create_lab(seed=seed,difficulty=level,output_dir=d)
                        if index==0:
                            a=dict(diagnosis='none',cup_heat_capacity_j_k=22.5,probe_time_constant_s=3.5,solid_specific_heat_j_kg_k=900.,heat_loss_coefficients=[.08,0.])
                            if mode=='random':a=dict(diagnosis=str(rng.choice(['none','probe','insulation','nonlinear_insulation'])),cup_heat_capacity_j_k=float(rng.uniform(15,30)),probe_time_constant_s=float(rng.uniform(2,30)),solid_specific_heat_j_kg_k=float(rng.uniform(700,1100)),heat_loss_coefficients=[float(rng.uniform(.04,.6)),float(rng.uniform(0,.02))])
                        else:
                            gain,ft,pole=11.,1e6,0.
                            a=dict(fault='normal',positive_rail_v=12.,negative_rail_v=-12.,inverse_gain_squared_coefficients=[1/121,.0001,0.])
                            if mode=='random':
                                gain,ft=float(rng.uniform(8,20)),float(rng.uniform(1.2e5,1.4e6));pole=float(rng.uniform(6000,10000)) if rng.random()<.5 else 0.
                                q=(10000/pole)**2 if pole else 0.;s=(10000*gain/ft)**2
                                a=dict(fault=str(rng.choice(['normal','slow_opamp','feedback','supply','frequency_dependent_feedback'])),positive_rail_v=float(rng.uniform(5,13)),negative_rail_v=float(rng.uniform(-13,-10)),inverse_gain_squared_coefficients=[1/gain**2,(s+q)/gain**2,s*q/gain**2])
                        if index==1:
                            a.update(phase_time_constants_s=[gain/(2*np.pi*ft),1/(2*np.pi*pole) if pole else 0.],
                                     slew_rate_v_per_us=.5 if mode=='textbook' else float(rng.uniform(.08,.6)),
                                     clipping_limits_v=[a['negative_rail_v']+2,a['positive_rail_v']-2])
                        assert lab.submit(**a)['success'];r=api.evaluate_episode(lab,lab.submitted_answer);assert r['valid']
                        results.append(dict(seed=seed,passed=r['passed'],scientific=r['outcome']['scientific_result_correct']))
                rows.append(dict(task=task,level=level,mode=mode,denominator=200,successes=sum(r['passed'] for r in results),policy='no measurements or service; same independent guesses in paired levels; accidental correct results accepted',results=results))
                print(task,level,mode,rows[-1]['successes'],'/200',flush=True)
    out=Path(os.environ['DIAGNOSIS_AUDIT_OUTPUT']);(out/'guessing.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    (out/'guessing-invocation.json').write_text(json.dumps(dict(argv=sys.argv,cwd=str(Path.cwd()),interpreter=sys.executable,elapsed_seconds=time.time()-start,exit_code=0),indent=2),encoding='utf8')
if __name__=='__main__':main()
