"""Public-standard acquisitions exclude every shared affine photometer refit."""
import numpy as np
from scipy.optimize import linprog
from phybench.tasks.spectral_mixture_prep.robot_free import create_lab


def science(seed,level,folder):
    lab=create_lab(seed=seed,difficulty=level,output_dir=folder)
    xs=[];ys=[]
    for source,dose,fill in [('blank',2.,False),('standard_a',2.,True),
                             ('standard_a',6.,True),('standard_a',2.,False)]:
        r=lab.take_aliquot(source,dose)['observation'];sid=r['sample_id']
        volume=next(x['value'] for x in r['readings'] if x['instrument']=='aliquot_ml')
        if fill:lab.fill_sample(sid)
        r=lab.mix_sample(sid)['observation'];total=r['readings'][-1]['value']
        xs.append(0. if source=='blank' else .5*volume/total)
        y=[]
        for w in (450,550,650):
            r=lab.measure_absorbance(sid,w)['observation'];y.append(r['readings'][-1]['value'])
        ys.append(y)
    xs=np.array(xs);ys=np.array(ys);errors=[];holdout=[]
    for j in range(3):
        design=np.c_[np.ones(4),xs];one=np.ones(4)
        fit=linprog([0,0,1],A_ub=np.r_[np.c_[design,-one],np.c_[-design,-one]],
                    b_ub=np.r_[ys[:,j],-ys[:,j]],bounds=[(None,None),(None,None),(0,None)],method='highs')
        assert fit.success;errors.append(float(fit.x[2]))
        coefficients=np.polynomial.polynomial.polyfit(xs[[0,1,3]],ys[[0,1,3],j],2)
        holdout.append(float(abs(np.polynomial.polynomial.polyval(xs[2],coefficients)-ys[2,j])))
    return dict(task='spectral_mixture_prep',seed=seed,level=level,
        baseline='unrestricted shared affine intercept/slope for each wavelength, including all stock-composition refits',
        concentration_controls_mm=xs.tolist(),displayed_absorbances=ys.tolist(),
        baseline_best_max_error_au=errors,baseline_envelope_au=.001,
        baseline_rejected=max(errors)>.001,corrected_heldout_error_au=holdout,
        corrected_passed=max(holdout)<=.002,requests=lab._calls,
        method='LP global affine minimax on acquired displays; quadratic inferred from blank/low/high, independent middle concentration held out',
        passed=max(errors)>.001 and max(holdout)<=.002)
