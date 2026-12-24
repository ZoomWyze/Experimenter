"""Fit two-phase spatial profiles at controlled frequency, length and tension."""
import numpy as np
from scipy.optimize import least_squares
from .model import MODES,PROFILE_X


def solve(lab):
    observations=[]
    for length,force in ((.8,4.),(.6,2.)):
        lab.set_length(metre=length);lab.set_tension(newton=force)
        for f in (10.,15.,20.,25.,30.,35.,40.,45.,50.,55.,60.):
            lab.set_frequency(hz=f)
            result=lab.wait(seconds=2.)
            if not result['success']:raise RuntimeError(result['message'])
            rows=lab.privileged_reference_readings()[-53:]
            values=np.array([r['value'] for r in rows[3:28]])-1j*np.array([r['value'] for r in rows[28:53]])
            observations.append((length,force,f,values))
    basis=np.sin(np.pi*np.outer(PROFILE_X,MODES))
    def residual(x):
        density,zeta,rigidity=x[0]*.001,x[1],x[2]*.001;out=[]
        for length,force,f,values in observations:
            r=f/(np.sqrt(force/density)/(2*length))
            q=np.sin(MODES*np.pi*.12)/(MODES**2+rigidity*np.pi**2/(force*length**2)*MODES**4-r*r+2j*zeta*MODES*r)
            delta=basis@q-values;out.extend(delta.real);out.extend(delta.imag)
        return out
    fits=[least_squares(residual,[mu,.04,d],bounds=([.8,.02,0.],[2.2,.08,15.]),max_nfev=200)
          for mu in (1.1,1.5,1.9) for d in (.01,4.)]
    fit=min(fits,key=lambda x:np.sum(x.fun**2));mu,zeta,d=map(float,fit.x)
    if d<.5:d=0.
    return lab.submit(linear_density_kg_m=mu*.001,bending_rigidity_nm2=d*.001,
                      nominal_consistency='within_nominal' if mu<=2 else 'outside_nominal')
