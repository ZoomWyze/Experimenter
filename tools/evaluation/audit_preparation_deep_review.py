"""Independent charge-balance/quantization envelopes; development seeds only."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
from scipy.optimize import root

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'src'),str(ROOT)]
from phybench.tasks.buffer_prep.model import BufferModel

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    command=a.output/'physics-command.json';assert not command.exists()
    record=dict(argv=sys.orig_argv,cwd=str(Path.cwd()),interpreter=sys.executable,
                source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),started_unix=time.time(),
                scope='buffer 20 seeds x 2 scientific families x 8 pH x 7 capacity; deterministic quantization corners',
                no_rtx=True,no_provider_calls=True)
    command.write_text(json.dumps(record,indent=2),encoding='utf8');rows=[]
    for seed in range(20):
        for level in ('L1','L3'):
            m=BufferModel(seed=seed,difficulty=level)
            for ph in np.linspace(4.4,5.1,8):
                for beta in np.linspace(6.,9.,7):
                    def equations(x):return [m.ph(*x)-ph,m.capacity(*x)-beta]
                    sol=root(equations,[10.,80.]);assert sol.success
                    dose,water=map(float,sol.x)
                    assert 0<=dose<=50 and 0<=water and dose+water+50<=250
                    minus=m.challenge_ph(dose,water,-.0002);plus=m.challenge_ph(dose,water,.0002)
                    secant=.4/(plus-minus);d=plus-minus
                    # Endpoint rounding errors <=.00005 each; delta-pH error <=.0001.
                    instrument=round(.4/(round(plus,4)-round(minus,4)),2)
                    bound=abs(secant-beta)+secant*.0001/(d-.0001)+.005
                    rows.append(dict(seed=seed,level=level,ph=float(ph),beta=float(beta),
                        dose_ml=dose,water_ml=water,secant=secant,display=instrument,
                        finite_secant_bias=abs(secant-beta),total_absolute_error=abs(instrument-beta),
                        propagated_absolute_bound=bound,propagated_relative_bound=bound/beta))
    maximum=lambda k:max(r[k] for r in rows)
    # Independent ratio error envelope for a fully dissolved valid product.
    # E>=.60*18 mg and V<=40mL imply cE>=.27mg/mL. No success-rate inference.
    cmin=.60*18/40;dc=.00005/.3;dr=.0005
    activity_bound=(dr+100*dc)/(cmin-dc)+.005
    result=dict(buffer_rows=rows,buffer_max_finite_secant_bias=maximum('finite_secant_bias'),
        buffer_max_propagated_relative_bound=maximum('propagated_relative_bound'),
        buffer_max_actual_relative_error=max(r['total_absolute_error']/r['beta'] for r in rows),
        buffer_scope='Target domain only; artifact-free calibrated cell. Not a global bound outside pH 4.40..5.10, beta 6..9.',
        enzyme=dict(minimum_final_E_concentration_mg_ml=cmin,E_concentration_error_mg_ml=dc,
                    rate_error_U_ml=dr,specific_activity_absolute_bound_U_mg=activity_bound,
                    scope='Fully dissolved valid product, 0..100 U/mg E; quantization only, not unmodeled calibration bias.'),
        headspace=dict(area_error=.5,fraction_absolute_error=.5/1e5,
                       scope='Certified complete recovery, fixed 1 mg wet assay portion; specimen already removed from product.'),
        acceptance_tolerances_changed=False)
    assert maximum('propagated_relative_bound')<.01
    assert all(r['total_absolute_error']<=r['propagated_absolute_bound']+1e-10 for r in rows)
    (a.output/'physics-envelope.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    record.update(elapsed_seconds=time.time()-record['started_unix'],exit_code=0)
    command.write_text(json.dumps(record,indent=2),encoding='utf8')
    print(json.dumps({k:v for k,v in result.items() if k!='buffer_rows'},indent=2))

if __name__=='__main__':main()
