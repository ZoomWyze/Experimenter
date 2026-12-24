"""Public display-only frequency response inference; no lock or mandatory validation."""
import numpy as np
from scipy.optimize import least_squares
FREQUENCIES=(500.,3000.,8000.,20000.,45000.)
REPEATS=9
AMPLITUDE=.05

def reference_solve(lab):
    def call(name,**kwargs):
        before=len(lab.reference_readings());r=getattr(lab,name)(**kwargs)
        if not r['success']:raise RuntimeError(r['message'])
        rows=lab.reference_readings()[before:] if lab.visual_only else r['observation']['readings']
        return {row['instrument']:row['value'] for row in rows}
    rails=call('measure_rails');step=call('acquire_step');call('set_amplitude',amplitude_v=AMPLITUDE)
    observed=[];inputs=[];phases=[]
    for f in FREQUENCIES:
        call('set_frequency',frequency_hz=f);samples=[call('acquire_scope') for _ in range(REPEATS)]
        observed.append(float(np.median([s['output_fundamental_v'] for s in samples])))
        inputs.append(float(np.median([s['input_peak_v'] for s in samples])))
        phases.append(float(np.median([s['phase_deg'] for s in samples])))
    ys=np.array(observed);vs=np.array(inputs);z=(np.array(FREQUENCIES)/10000)**2
    scale=np.array([.01,.001,.0001])
    def prediction(x,n):return vs/np.sqrt(np.polynomial.polynomial.polyval(z,x*scale[:n]))
    base=least_squares(lambda x:prediction(x,2)-ys,[1.,.2],bounds=([1e-5,0],[100,1e5]),x_scale='jac').x
    nonlinear=max(abs(prediction(base,2)-ys))>.003
    if nonlinear:
        fit=least_squares(lambda x:prediction(x,3)-ys,[base[0],base[1],1.],bounds=([1e-5,0,0],[100,1e5,1e5]),x_scale='jac',max_nfev=1000).x
        coefficients=(fit*scale).tolist()
    else:coefficients=(base*scale[:2]).tolist()+[0.]
    gain=1/np.sqrt(coefficients[0]);ft=gain*10000*np.sqrt(coefficients[0]/max(coefficients[1],1e-16))
    frequencies=np.asarray(FREQUENCIES)
    # Both pole orders are scientifically equivalent; fit phase independently
    # from the amplitude-only law, which cannot determine polarity/all-pass terms.
    phase_fit=least_squares(lambda x:-np.degrees(np.arctan(frequencies*x[0]/10000)+np.arctan(frequencies*x[1]/10000))-phases,
                            [.1,1.],bounds=([0,0],[30,30]),x_scale='jac',max_nfev=500).x
    phase_constants=(phase_fit/(2*np.pi*10000)).tolist()
    fault='frequency_dependent_feedback' if nonlinear else 'supply' if rails['positive_rail_v']<10 or rails['negative_rail_v']>-10 else 'feedback' if gain>13 else 'slow_opamp' if ft<4e5 else 'normal'
    if fault!='normal':
        call('power_off');call('replace_module',module={'frequency_dependent_feedback':'feedback','supply':'supply','feedback':'feedback','slow_opamp':'opamp'}[fault]);call('power_on')
    return lab.submit(fault,rails['positive_rail_v'],rails['negative_rail_v'],coefficients,
                      phase_time_constants_s=phase_constants,slew_rate_v_per_us=step['step_slew_v_per_us'],
                      clipping_limits_v=[step['negative_clip_v'],step['positive_clip_v']])
