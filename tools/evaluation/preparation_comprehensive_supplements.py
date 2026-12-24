"""Concrete no-assay counterexample and product-tolerance calculations.

Developer-only: the tolerance calculations may inspect the model to establish
an actuator lower bound, whereas the fixed extraction policy reads no truth.
No model provider, GPU, service restart or historical evidence mutation.
"""
from __future__ import annotations
import argparse
import importlib
from pathlib import Path
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT)]
from tools.evaluation.audit_preparation_comprehensive import write, digest


def shortcuts(out):
    from phybench.tasks.acid_base_liquid_liquid_extraction import robot_free as api
    from phybench.tasks import get_task
    ph = 5.30
    # Conservative independent extremes bound every actual parameter draw.
    da_min = 7 / (1 + 10**(4.88-ph) + 10**(4.88+5.4-2*ph))
    db_max = 5 / (1 + 10**(7.32-ph))
    a_min = 100*(1-(20/(20+10*da_min))**3)
    b_max = 100*(1-(20/(20+10*db_max))**3)
    certificate = dict(ph=ph,contacts=3,solvent_each_ml=10.,solvent_total_ml=30.,
                       worst_effective_da=da_min,worst_effective_db=db_max,
                       recovery_lower_bound=a_min/100,purity_lower_bound=a_min/(a_min+b_max),
                       method='monotonic partition bounds on the full parameter boxes, including second protonation',
                       guaranteed_all_four_levels=a_min/100>=.92 and a_min/(a_min+b_max)>=.92)
    write(out/'extraction-analytic-certificate.json',certificate)
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        for level in get_task('acid_base_liquid_liquid_extraction').metadata['difficulties']:
            for seed in range(1000):
                lab=api.create_lab(seed=seed,difficulty=level,output_dir=tmp)
                for _ in range(3):
                    for name,args in (('set_ph',dict(ph=ph)),('add_solvent',dict(volume_ml=10.)),
                                      ('equilibrate',dict(seconds=10)),('separate',dict(destination='product'))):
                        response=getattr(lab,name)(**args)
                        assert response['success'],response
                lab.submit()
                result=api.evaluate_episode(lab,lab.submitted_answer)
                rows.append(dict(task=lab.task_id,level=level,seed=seed,passed=result['passed'],
                                 calls=result['diagnostics']['tool_requests'],
                                 recovery=lab.truth()['recovery'],purity=lab.truth()['purity'],
                                 measurement_actions=sum(r['type']=='tool_call' and r['name'].startswith('assay') for r in lab.transcript)))
            print(level,'zero-assay fixed recipe',sum(r['passed'] for r in rows if r['level']==level),'/1000',flush=True)
            write(out/'extraction-no-assay-matrix.json',rows)
    return certificate['guaranteed_all_four_levels'] and all(r['passed'] for r in rows)


def tolerances(out):
    from phybench.tasks.buffer_prep.model import BufferModel
    rows=[]
    for seed in range(1000):
        for level in ('L1','L3'):
            model=BufferModel(seed=seed,difficulty=level)
            dose=round(model.volume_for_ph(model.target_ph)/.05)*.05
            rows.append(dict(task='buffer_prep',seed=seed,level=level,nearest_actuator_error_ph=abs(model.ph(dose)-model.target_ph),gate_ph=.05))
    write(out/'actuator-quantization.json',rows)
    # These logical implications do not require random samples.
    write(out/'redundant-final-conditions.json',dict(
        recrystallization=dict(purity_floor=.985,implied_min_onset_c=80.2-100*.015,
                               implied_max_clear_c=80.2+30*.015,implied_max_width_c=130*.015,
                               implied_min_mass_g=2*.85*.6,
                               redundant=['melting_onset','melting_clear','melting_width','remaining_mass']),
        column=dict(implied_min_mass_mg=100*.42*.30,redundant=['remaining_mass']),
        ester=dict(implied_min_mass_g=.14*.60*130.187,redundant=['product_mass']),
        interpretation='Redundant checks do not reject extra physical products in the implemented model; they are not independent scientific validation.'))
    return True


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase',choices=('shortcuts','tolerances'))
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    command=a.output/(a.phase+'-command.json')
    if command.exists():raise FileExistsError(command)
    record=dict(argv=sys.orig_argv,cwd=str(Path.cwd()),interpreter=sys.executable,
                source_sha256=digest(Path(__file__)),started_unix=time.time(),
                development_seeds=[0,999],no_provider_calls=True,no_gpu=True)
    write(command,record);ok=False
    try:ok=globals()[a.phase](a.output)
    finally:
        record.update(exit_code=int(not ok),elapsed_seconds=time.time()-record['started_unix'])
        write(command,record)
    return record['exit_code']


if __name__=='__main__':raise SystemExit(main())
