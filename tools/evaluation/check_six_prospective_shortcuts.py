"""Development no-evidence random/textbook controls; not a real agent evaluation."""
import argparse
import importlib
import json
from pathlib import Path
import random
import tempfile

TASKS=('buffer_prep','spectral_mixture_prep','gravity','refraction','ph_meter_fault','rc_circuit_fault')


def guess(lab, task, strategy, rng):
    textbook=strategy=='textbook_fabrication'
    if task=='buffer_prep':
        setup=lab.public_setup();lab.prepare_beaker()
        ratio=10**(setup['target_ph']-4.76)
        remaining=25*ratio/(1+ratio) if textbook else rng.uniform(1,23)
        while remaining>=.05:
            dose=min(remaining,setup['max_single_addition_ml'])
            lab.add_titrant(dose);remaining-=dose
        return dict(beaker_id=0,measurements=[dict(burette_reading_ml=remaining,ph=setup['target_ph'])])
    if task=='spectral_mixture_prep':
        setup=lab.public_setup()
        for i,source in enumerate(('stock_a','stock_b')):
            dose=100*setup['target_concentrations_mm'][i]/2.5 if textbook else rng.uniform(5,25)
            lab.transfer_stock(source,dose)
        lab.fill_batch();lab.mix_batch()
        return dict(batch_revision=lab.revision,measurements=[dict(reading_id='invented',instrument='absorbance',value=.4,unit='AU')])
    if task=='gravity':
        return dict(gravity_constant=True,conclusion='Constant gravitational acceleration',
            g_estimate_m_s2=9.81 if textbook else rng.uniform(4,13.5),g_unit='m/s^2',
            reasoning='A constant field fits the fabricated parabolic observations.',
            estimation_drop_ids=[0],validation_drop_ids=[1],measurements=[
                dict(drop_id=i,time_s=t,height_m=2.25-.5*9.81*t*t) for i in (0,1) for t in (.1,.2,.4)])
    if task=='refraction':
        return dict(cauchy_a=1.7 if textbook else rng.uniform(1.5,2.),cauchy_b_um2=0.,
            measurements=[dict(wavelength_nm=w,incident_angle_deg=40.,incident_side='air_to_medium',
                               refracted_angle_deg=22.22) for w in (450,532,650)])
    if task=='ph_meter_fault':
        return dict(fault_type='offset',offset_ph=.6 if textbook else rng.uniform(-.9,.9),
            slope=1.,corrected_sample_ph=7. if textbook else rng.uniform(4,9.4),
            measurements=[dict(solution=s,ph=p+.6) for s,p in
                          (('buffer_4',4),('buffer_7',7),('buffer_10',10),('sample',7))])
    return dict(fault_type='none',resistance_ohm=lab.public_setup()['nominal_device_resistance_ohm']
                if textbook else rng.uniform(9000,16000),capacitance_uf=1000. if textbook else rng.uniform(800,1100),
                leakage_us=0.,measurements=[dict(reading_id='invented',instrument='capacitor_v',value=3.,unit='V')])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seeds',type=int,default=300)
    parser.add_argument('--tasks',nargs='+',choices=TASKS,default=TASKS)
    args=parser.parse_args()
    if not 1<=args.seeds<=1000:parser.error('development seeds only')
    args.output.mkdir(parents=True,exist_ok=False)
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        for task in args.tasks:
            api=importlib.import_module(f'phybench.tasks.{task}.robot_free')
            for level in ('L1','L2','L3'):
                for strategy in ('random','textbook_fabrication'):
                    rows=[]
                    for seed in range(args.seeds):
                        lab=api.create_lab(seed=seed,difficulty=level,output_dir=Path(tmp)/task/level/strategy/str(seed))
                        answer=guess(lab,task,strategy,random.Random(47219+seed))
                        result=api.evaluate_episode(lab,answer)
                        rows.append(dict(seed=seed,passed=result['passed'],scientific_result_correct=result['outcome']['scientific_result_correct'],
                            evidence_sufficient=result['outcome']['evidence_sufficient'],failed_gates=result['failed_gates']))
                    results.append(dict(task=task,level=level,strategy=strategy,passed=sum(r['passed'] for r in rows),
                        total=len(rows),version=result['version'],evaluator_sha256=result['evaluator_sha256'],rows=rows))
            print(task,'complete',flush=True)
            (args.output/'summary.json').write_text(json.dumps(dict(kind=__doc__,track='numeric',results=results),indent=2)+'\n',encoding='utf-8')
    return 0 if all(r['passed']==0 if r['strategy']=='random' else r['passed']/r['total']<=.02 for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
