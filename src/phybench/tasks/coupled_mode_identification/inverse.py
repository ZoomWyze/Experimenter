"""Observation-only inverse and local bounded display sensitivity."""
import numpy as np
from scipy.optimize import least_squares
from .model import response
KEYS=('k1_n_m','k2_n_m','k12_n_m','k23_n_m','k3_n_m')
def values(parameters,settings):
    z=response(parameters,settings['frequency'],settings['drive'],settings['force'],settings['added_mass'])
    return np.array([z[0].real,z[0].imag,z[1].real,z[1].imag])
def fit_candidates(observations):
    # Dynamic equilibrium gives a linear first-row estimate, avoiding local
    # minima caused by moving narrow resonances during direct response fitting.
    aa=[];bb=[];second=[]
    for s,y in observations:
        x1=(y[0]+1j*y[1])/1000.;x2=(y[2]+1j*y[3])/1000.;w=2*np.pi*s['frequency']
        d=w*w-1j*.10*w
        aa.append([x1,x1-x2]);bb.append((s['force'] if s['drive']==0 else 0)+d*(.25+s['added_mass'])*x1)
        second.append((s,x1,x2,d))
    def real_solve(a,b):
        a=np.asarray(a);b=np.asarray(b)
        return np.linalg.lstsq(np.vstack([a.real,a.imag]),np.r_[b.real,b.imag],rcond=None)[0]
    k1,k12=real_solve(aa,bb)
    a2=[];b2=[];simple=[]
    for s,x1,x2,d in second:
        target=(s['force'] if s['drive']==1 else 0)+k12*x1+d*.30*x2
        a2.append([target,d*.18*x2,-x2]);b2.append(d*.18*target)
        simple.append((target-k12*x2,x2))
    b,a,h=real_solve(a2,b2);k23=np.sqrt(max(.01,a*b-h));k3=b-k23;k2=a-k12-k23
    k2simple=float(real_solve([[x] for y,x in simple],[y for y,x in simple])[0])
    candidates=[]
    for family,start,lo,hi in [
        ('two_visible_modes',[k1,k2simple,k12],[8.,8.,1.],[32.,36.,16.]),
        ('coupled_attachment',[k1,k2,k12,k23,k3],[8.,8.,1.,1.,3.],[32.,36.,16.,13.,20.])]:
        def unpack(v):return list(map(float,v))+[0.,10.] if len(v)==3 else list(map(float,v))
        def residual(v):return np.concatenate([values(unpack(v),s)-y for s,y in observations])
        initial=np.clip(start,np.array(lo)+.001,np.array(hi)-.001)
        solved=least_squares(residual,initial,bounds=(lo,hi),max_nfev=1200,xtol=1e-11,ftol=1e-11,gtol=1e-11,x_scale='jac')
        candidates.append(dict(family=family,parameters=unpack(solved.x),residuals=residual(solved.x).tolist(),rank=int(np.linalg.matrix_rank(solved.jac)),linear_bounds=(abs(np.linalg.pinv(solved.jac))@np.full(len(solved.fun),.0005)).tolist(),cost=float(np.sum(solved.fun**2))+len(start)*1e-6))
    return candidates

def fit(observations):
    result=min(fit_candidates(observations),key=lambda c:c['cost'])
    return result['family'],result['parameters']
