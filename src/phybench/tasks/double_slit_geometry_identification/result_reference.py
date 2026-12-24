"""Fit the full detector response, including an independently variable phase."""
import numpy as np
from scipy.optimize import differential_evolution,least_squares


def solve(lab):
    records=[]
    for wavelength,distance in ((500,.9),(600,1.2),(650,1.3)):
        lab.set_wavelength(wavelength_nm=wavelength)
        lab.set_screen_distance(distance_m=distance)
        copies=[]
        for _ in range(3):
            result=lab.capture_pattern()
            if not result['success']:raise RuntimeError(result['message'])
            ids={r['reading_id'] for r in result['observation']['readings']}
            rows=[r for r in lab.reference_readings() if r['reading_id'] in ids and r['instrument']=='intensity']
            copies.append([r['value'] for r in rows])
        records.append((wavelength,distance,np.array([r['position_mm'] for r in rows]),np.median(copies,axis=0)))
    def residual(p):
        d,a,phase=p;out=[]
        for wavelength,distance,y,values in records:
            sine=y*.001/np.sqrt(distance**2+(y*.001)**2)
            carrier=np.pi*d*.001*sine/(wavelength*1e-9)
            envelope=a*.001*sine/(wavelength*1e-9)
            out.extend(np.sinc(envelope)**2*np.cos(carrier+phase)**2-values)
        return np.array(out)
    fit=differential_evolution(lambda x:np.sum(residual(x)**2),[(.35,1.),(.10,.15),(0.,1.3)],
                               seed=821,popsize=12,tol=1e-8,maxiter=180)
    p=least_squares(residual,fit.x,bounds=([.35,.1,0],[1.,.15,1.3])).x
    d,a,phase=map(float,p)
    if phase<.05:phase=0.
    ratio=int(round(d/a))
    orders=[] if phase else [n for n in range(-12,13) if n and n%ratio==0]
    return lab.submit(separation_mm=d,width_mm=a,phase_offset_rad=phase,missing_orders=orders)
