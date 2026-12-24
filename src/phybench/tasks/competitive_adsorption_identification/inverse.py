"""Observation-only inverse model. Never receives a laboratory, seed or truth."""
from functools import lru_cache
import numpy as np
from scipy.optimize import least_squares
from .model import advance

def predict_records(parameters,records):
    state=np.zeros((3,3,2));out=[]
    for condition,fresh,values in records:
        if fresh:state=np.zeros((3,3,2))
        _,prediction,state=advance(parameters,state,**dict(condition))
        out.append(prediction)
    return out

@lru_cache(maxsize=256)
def fit_records(records):
    def residual(x,dual):
        p=np.r_[x,0.,0.] if not dual else x
        return np.concatenate([(prediction-np.asarray(values).reshape(5,2)).ravel()
            for prediction,(_,_,values) in zip(predict_records(p,records),records) if values is not None])
    single=least_squares(residual,[.8,2.25,5.5,.85],args=(False,),
        bounds=([.5,1,3,.4],[1.1,4,9,1.4]),diff_step=1e-4,max_nfev=80,ftol=2e-7)
    maximum=float(np.max(np.abs(single.fun)))
    dual=maximum>.0015+1e-12
    fit=(least_squares(residual,[.8,2.25,5.5,.85,.35,.055],args=(True,),
        bounds=([.5,1,3,.4,.00001,.00001],[1.1,4,9,1.4,.5,.12]),
        diff_step=1e-4,max_nfev=120,ftol=2e-7) if dual else single)
    p=fit.x.tolist() if dual else [*fit.x,0.,0.]
    # Linearized uncertainty from independent uniform detector quantization.
    jac=np.asarray(fit.jac);rank=int(np.linalg.matrix_rank(jac))
    se=(.001/np.sqrt(12)*np.sqrt(np.diag(np.linalg.pinv(jac.T@jac)))).tolist()
    if not dual:se += [0.,0.]
    per_event=[float(np.max(np.abs(pred-np.array(values).reshape(5,2)))) if values is not None else None
        for pred,(_,_,values) in zip(predict_records([*single.x,0.,0.],records),records)]
    return dict(parameters=list(map(float,p)),mechanism='dual_domain' if dual else 'single_domain',
        max_residual=float(np.max(np.abs(fit.fun))),single_max_residual=maximum,
        single_event_residuals=per_event,parameter_se=se,rank=rank)

def identify(records):return tuple(fit_records(records)['parameters'])
