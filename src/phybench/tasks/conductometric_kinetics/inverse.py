"""Observation-only integrated-law fitting and local bounded sensitivity analysis."""
import numpy as np
from scipy.optimize import least_squares
from .model import conductivity

def evaluate(points, p):
    k, energy, fraction, offset = p
    return np.array([conductivity(t,e,b,temp,fraction,k,energy,offset) for t,e,b,temp in points])

def input_bounds(points, p):
    step=.001
    thermal=[];temporal=[]
    for t,e,b,temp in points:
        thermal.append(abs(conductivity(t,e,b,temp+step,p[2],p[0],p[1],p[3])-
            conductivity(t,e,b,temp-step,p[2],p[0],p[1],p[3]))/(2*step)*.05)
        temporal.append(abs(conductivity(t+step,e,b,temp,p[2],p[0],p[1],p[3])-
            conductivity(t-step,e,b,temp,p[2],p[0],p[1],p[3]))/(2*step)*.5)
    return .005+np.array(thermal)+np.array(temporal)

def solve(function, y, initial, lower, upper):
    return least_squares(lambda p:function(p)-y,initial,bounds=(lower,upper),
        x_scale='jac',ftol=1e-11,xtol=1e-11,gtol=1e-11,max_nfev=400)

def fit_observations(points, observed, standard):
    y=np.r_[observed, standard]
    function=lambda p:np.r_[evaluate(points,p),1.41+p[3]]
    offset=standard-1.41
    candidates=[solve(function,y,[.12,45,f,offset],
        [.03,20,.4,max(-.3,offset-.005)],[.30,80,1.2,min(.3,offset+.005)]) for f in (.65,1.)]
    fitted=min(candidates,key=lambda r:sum(r.fun*r.fun));p=fitted.x
    budgets=np.r_[input_bounds(points,p),.005]
    bounds=abs(np.linalg.pinv(fitted.jac))@budgets
    allowances=np.r_[budgets[:-1]+.010,.005]
    return dict(parameters=p.tolist(),linear_bounds=bounds.tolist(),rank=int(np.linalg.matrix_rank(fitted.jac)),
        residuals=fitted.fun.tolist(),max_normalized_residual=float(max(abs(fitted.fun)/allowances)),
        max_residual=float(max(abs(fitted.fun))),input_bounds=budgets.tolist(),
        calibrated_offset_bound=.005+abs(float(p[3])-offset))

def fit_series(points, observed, p, offset_bound):
    # A single temperature identifies f and k(T), while the offset is calibrated.
    temperature=points[0][3]
    k_at_temperature=p[0]*np.exp(p[1]*1000/8.314*(1/298.15-1/(temperature+273.15)))
    fun=lambda q:evaluate(points,[q[0],0.,q[1],p[3]])
    fitted=solve(fun,np.asarray(observed),[float(k_at_temperature),p[2]],[.001,.4],[3.,1.2])
    bounds=abs(np.linalg.pinv(fitted.jac))@(input_bounds(points,p)+offset_bound)
    return dict(fraction=float(fitted.x[1]),fraction_bound=float(bounds[1]),rank=int(np.linalg.matrix_rank(fitted.jac)))
