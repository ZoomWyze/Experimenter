"""Valid zero-measurement textbook/random final answers; no evidence rejection."""
import importlib
import json
import math
import random
import tempfile
from pathlib import Path
from phybench.tasks import get_task

def run():
    rows=[]
    rng=random.Random(102301)
    for task in ('ammeter_calibration_fault',):
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in get_task(task).metadata['difficulties']:
            for mode in ('textbook','random'):
                count=0
                for seed in range(200):
                    with tempfile.TemporaryDirectory() as directory:
                        lab=api.create_lab(seed=seed,difficulty=level,output_dir=Path(directory))
                        if task=='ammeter_calibration_fault':
                            from phybench.tasks.ammeter_calibration_fault.model import nominal_shunt,FAULTS
                            zero=0. if mode=='textbook' else rng.uniform(-8,8)
                            shunts={k:nominal_shunt(k)*(1 if mode=='textbook' else rng.uniform(.8,1.2)) for k in ('low','high')}
                            answer=dict(fault_type='none' if mode=='textbook' else rng.choice(FAULTS),zero_offset_div=zero,
                                        low_shunt_ohm=shunts['low'],high_shunt_ohm=shunts['high'],
                                        response_coefficients={k:[zero,100. if mode=='textbook' else rng.uniform(80,120),0.,0.] for k in ('low','high')})
                        accepted=lab.submit(**answer)
                        assert accepted['success'],accepted
                        result=api.evaluate_episode(lab,lab.submitted_answer)
                        count+=result['passed']
                row=dict(task=task,level=level,mode=mode,seeds='0..199',denominator=200,successes=count,
                         policy='correct guesses accepted; no measurement or repair performed')
                rows.append(row)
                print(task,level,mode,count,'/ 200',flush=True)
    Path('runs/experiment-audit-20261123-diagnosis-first-two/guessing.json').write_text(json.dumps(rows,indent=2),encoding='utf8')

if __name__=='__main__':run()
