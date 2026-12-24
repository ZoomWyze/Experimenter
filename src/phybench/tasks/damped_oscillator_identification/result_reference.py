"""Fit measured complex transfer values without hypothesis or prediction gates."""
import numpy as np
from scipy.optimize import least_squares


def solve(lab, *, alternative=False):
    samples=[]
    frequencies = (2.2, 2.85, 3.45, 4.05, 4.55, 4.8) if alternative else (2.1, 2.7, 3.3, 3.9, 4.5, 4.9)
    for f in frequencies:
        lab.set_drive_frequency(frequency_hz=f)
        observations=[]
        for _ in range(3):
            result=lab.drive_sample()
            if not result['success']:raise RuntimeError(result['message'])
            ids={r['reading_id'] for r in result['observation']['readings']}
            rows=[r for r in lab.reference_readings() if r['reading_id'] in ids]
            values={r['instrument']:r['value'] for r in rows}
            observations.append([values['response_amplitude_mm'],values['phase_deg'],values['drive_amplitude_mm']])
        amplitude,phase,drive=np.median(observations,axis=0)
        amplitude=min(row[0] for row in observations)
        samples.append((f,amplitude/drive*np.exp(-1j*np.radians(phase))))
    def residual(x):
        f0,zeta,c=x
        r=np.array([s[0] for s in samples])/f0
        delta=1/(1-r*r+2j*zeta*r)+c-np.array([s[1] for s in samples])
        return np.r_[delta.real,delta.imag]
    fits=[least_squares(residual,[f0,.08,c],bounds=([2.,.02,0.],[5.,.5,1.]))
          for f0 in (2.5,3.4,4.3) for c in (.001,.5)]
    fit=min(fits,key=lambda x:np.sum(x.fun**2))
    f0,zeta,c=map(float,fit.x)
    if c<.05:c=0.
    return lab.submit(natural_frequency_hz=f0,damping_ratio=zeta,feedthrough=c,
                      model_family='elastic_feedthrough' if c else 'baseline')
