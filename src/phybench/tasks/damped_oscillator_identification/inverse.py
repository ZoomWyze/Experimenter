"""Joint oscillator response fits using only acquired quantized instruments."""
import math
import numpy as np
from scipy.optimize import least_squares
ALLOWANCES={'decay':.006,'amplitude':.0105,'phase':.45}

def value(point,p):
    f0,zeta=p
    if point['kind']=='decay':return math.exp(-2*math.pi*zeta*f0*point['x'])
    r=point['x']/f0
    if point['kind']=='phase':return math.degrees(math.atan2(2*zeta*r,1-r*r))
    return point['drive']/math.sqrt((1-r*r)**2+(2*zeta*r)**2)

def fit(points,maximum_zeta=.60):
    def residual(p):return np.array([(value(q,p)-q['value'])/ALLOWANCES[q['kind']] for q in points])
    candidates=[]
    for start in ([3.3,min(.10,maximum_zeta-.001)],[3.3,min(.28,maximum_zeta-.001)]):
        r=least_squares(residual,start,bounds=([2.2,.02],[4.7,maximum_zeta]),
            max_nfev=300,x_scale='jac',ftol=1e-11,xtol=1e-11,gtol=1e-11)
        candidates.append(r)
    r=min(candidates,key=lambda r:sum(r.fun*r.fun))
    bounds=abs(np.linalg.pinv(r.jac))@np.ones(len(points))
    return dict(parameters=r.x.tolist(),linear_bounds=bounds.tolist(),rank=int(np.linalg.matrix_rank(r.jac)),
        normalized_residuals=r.fun.tolist(),max_normalized_residual=float(max(abs(r.fun))))

def decay_rate(points):
    def residual(p):return np.array([(math.exp(-p[0]*q['x'])-q['value'])/.006 for q in points])
    r=least_squares(residual,[3.],bounds=([.1],[30.]),ftol=1e-11,xtol=1e-11,gtol=1e-11)
    bound=float((abs(np.linalg.pinv(r.jac))@np.ones(len(points)))[0])
    return dict(rate=float(r.x[0]),bound=bound,max_normalized_residual=float(max(abs(r.fun))))
