"""Developer baseline-family exclusion, using acquired displays and broad refits.

No candidate evidence requirements are introduced by these quality checks.
"""
import importlib
import math
import tempfile
from pathlib import Path
import numpy as np
from scipy.optimize import linprog, minimize, brentq

def ammeter_exclusion(lab):
    model=lab._model
    name=model.fault.removeprefix('nonlinear_')
    ranges={'low':.1,'high':.3}
    # Exclude known corrupted events only in this privileged baseline-family audit.
    # The reference itself fitted ALL displays and had no anomaly identities.
    rows=[r for i,r in enumerate(lab.records) if r['revision']==0 and r['range_name']==name
          and 2*i not in model.anomalies]
    points=sorted(set((r['reference_v']/10/ranges[name],r['deflection']) for r in rows))
    x,y=np.array(points).T
    design=np.array([np.ones(len(x)),x]).T
    constraints=np.r_[np.c_[design,-np.ones(len(x))],np.c_[-design,-np.ones(len(x))]]
    fit=linprog([0.,0.,1.],A_ub=constraints,b_ub=np.r_[y,-y],bounds=[(None,None),(None,None),(0,None)],method='highs')
    assert fit.success,fit.message
    from phybench.tasks.ammeter_calibration_fault.evaluator import curve_error
    coefficients=lab.submitted_answer['response_coefficients'][name]
    return dict(baseline='arbitrary shared intercept and slope, unrestricted real coefficients',
                original_observations=points,baseline_parameters=fit.x[:2].tolist(),
                baseline_minimax_error=float(fit.x[2]),baseline_gate=.5,
                corrected_domain_error=curve_error(coefficients,model.coefficients(name,original=True)),
                corrected_gate=.5,heldout_domain='entire u=0..0.8; analytic extrema, including unmeasured conditions',
                variant=model.fault,power=model.power)


def audit_science(seeds):
    rows=[]
    for task,check in [('ammeter_calibration_fault',ammeter_exclusion)]:
        api=importlib.import_module('phybench.tasks.'+task+'.robot_free')
        for level in ('L3','L4'):
            for seed in seeds:
                with tempfile.TemporaryDirectory() as directory:
                    lab=api.create_lab(seed=seed,output_dir=Path(directory),difficulty=level)
                    api.reference_solve(lab)
                    result=check(lab)
                    result.update(task=task,level=level,seed=seed,
                                  reference_success=api.evaluate_episode(lab,lab.submitted_answer)['passed'])
                    rows.append(result)
    return rows

if __name__=='__main__':
    import json
    rows=audit_science(list(range(20))+[71,137,503,917])
    path=Path('runs/experiment-audit-20261123-diagnosis-first-two/science-matrix.json')
    path.write_text(json.dumps(rows,indent=2)+'\n',encoding='utf8')
    for task in sorted({r['task'] for r in rows}):
        subset=[r for r in rows if r['task']==task]
        print(task,len(subset),'minimum baseline error',min(r['baseline_minimax_error'] for r in subset),
              'maximum corrected error',max(r['corrected_domain_error'] for r in subset),flush=True)
    assert all(r['baseline_minimax_error']>r['baseline_gate'] and r.get('baseline_certified_lower_bound',r['baseline_minimax_error'])>r['baseline_gate'] and r['corrected_domain_error']<=r['corrected_gate'] and r['reference_success'] for r in rows)
