"""Development oracle reads displayed records, including privileged visual readings.

This is a CPU contract check, not a pixel-reading model evaluation.
"""
import numpy as np
from .model import conductivity


def fit(function, observations, initial, lower, upper):
    x = np.array(initial,dtype=float)
    low,high = np.array(lower),np.array(upper)
    y = np.array(observations)
    for _ in range(70):
        prediction = np.array(function(x))
        residual = y-prediction
        steps = np.maximum(abs(x)*1e-4,1e-5)
        jac = np.column_stack([(np.array(function(x+np.eye(len(x))[i]*steps[i]))-prediction)/steps[i] for i in range(len(x))])
        delta = np.linalg.lstsq(jac,residual,rcond=None)[0]
        improved = False
        for factor in (1.,.5,.25,.1,.01):
            candidate = np.clip(x+factor*delta,low,high)
            if np.sum((y-function(candidate))**2) < np.sum(residual**2):
                improved = True
                x = candidate
                break
        if not improved or np.linalg.norm(delta)<1e-8:
            break
    return x


def readings(lab):
    return [{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in lab.reference_readings()]


def reference_solve(lab):
    lab.state_hypothesis('Second-order kinetics with a potentially non-nominal ester stock.', 'Standards, fresh ratios and temperature changes separate offset, concentration and rate.')
    for _ in range(3):
        lab.measure_standard(1.41)
    standard_ids = {r['id'] for r in lab.standards}
    offset = float(np.median([r['value'] for r in lab.reference_readings()
                              if r['reading_id'] in standard_ids]))-1.41
    conditions,values = [],[]
    for ester,base,temp in [(30,20,20),(12,38,20),(30,20,40)]:
        lab.prepare(ester,base,temp)
        t = 0
        for dt in (0,120,360,720,1200):
            if dt:
                lab.wait(dt)
                t += dt
            conditions.append((t,ester,base,temp))
            values.append(next(r['value'] for r in reversed(lab.reference_readings()) if r['instrument']=='conductivity'))
    def predict(x):
        return np.array([conductivity(t,e,b,temp,x[0],x[1],x[2],offset) for t,e,b,temp in conditions])
    alpha,k,energy = fit(predict,values,[.85,.12,45],[.4,.03,20],[1.2,.3,80])
    return lab.submit(float(k),float(energy),float(alpha),readings(lab),'Independent standards checked the offset; cross-ratio and cross-temperature time series fitted the integrated second-order law.')
