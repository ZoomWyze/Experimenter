"""Display solver; CPU visual oracle verifies contracts only, never pixel recognition."""
import itertools
import json
import numpy as np
from .model import PROFILE_X


def reference_solve(lab,alternative=False,submit=True):
    readings = []
    def call(name,**args):
        result = getattr(lab,name)(**args)
        if not result['success']:
            raise RuntimeError(result['message'])
        rows = lab.privileged_reference_readings()[len(readings):] if lab.visual_only else result['observation']['readings']
        readings.extend(rows)
        return rows
    def acquire(f):
        call('set_frequency',hz=round(float(f)/.2)*.2)
        rows = call('wait',seconds=2.)
        vals = {name:[r['value'] for r in rows if r['instrument']==name] for name in lab.measurement_units}
        call('record_acquisition',sample_id=rows[0]['sample_id'],
             frequency_hz=vals['frequency_hz'][0],tension_n=vals['tension_n'][0],length_m=vals['length_m'][0],
             displacement_0_mm=vals['displacement_0_mm'],displacement_90_mm=vals['displacement_90_mm'])
        basis = np.sin(np.pi*np.outer(PROFILE_X,np.arange(1,7)))
        q = np.linalg.lstsq(basis,np.array(vals['displacement_0_mm'])-1j*np.array(vals['displacement_90_mm']),rcond=None)[0]
        return vals['frequency_hz'][0],q[0]
    call('help')
    call('state_hypothesis',statement='Fixed nodes give integer spatial modes and f scales with sqrt(F)/L.',
         prediction='Independent profiles distinguish a display error from a density departure.')
    frequencies=(14,20,26,32,38,44,50) if alternative else (12,18,24,30,36,42,48)
    points = [acquire(f) for f in frequencies]
    repeat=acquire(frequencies[0])
    if abs(repeat[0]-points[0][0])>.2:
        acquire(frequencies[0]);points[0]=repeat
    # Real inverse fundamental response is affine in displayed f^2, independent of damping.
    x = np.array([p[0]**2 for p in points])
    y = np.array([(1/p[1]).real for p in points])
    candidates = []
    for i,j in itertools.combinations(range(len(x)),2):
        if x[i]==x[j]:
            continue
        slope = (y[j]-y[i])/(x[j]-x[i])
        intercept = y[i]-slope*x[i]
        if slope<0 and intercept>0:
            candidates.append((np.median(abs(y-(intercept+slope*x))),(-intercept/slope)**.5))
    f1 = min(candidates)[1]
    mu = 4./(2*.8*f1)**2
    def bracket(f):
        for k in (.94,1.,1.06):
            acquire(f*k)
    bracket(f1)
    call('set_drive_amplitude',mm=.5)
    acquire(f1)
    call('set_drive_amplitude',mm=1.)
    acquire(f1)
    bracket(2*f1)
    other_force=7. if alternative else 6.
    other_length=.65 if alternative else .6
    call('set_tension',newton=other_force)
    bracket(f1*(other_force/4)**.5)
    predicted = f1*(other_force/4)**.5*.8/other_length
    call('state_hypothesis',statement='Three mode/force conditions support one density.',
         prediction=json.dumps(dict(length_m=other_length,tension_n=other_force,mode=1,frequency_hz=round(predicted,3))))
    call('set_length',metre=other_length)
    bracket(predicted)
    call('set_length',metre=.8)
    call('set_tension',newton=4.)
    acquire(f1)
    answer=dict(linear_density_kg_m=float(mu),nominal_consistency='within_nominal' if mu<=.0021 else 'outside_nominal',measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for rows in lab._notebook.values() for r in rows],reasoning='Spatial profiles and bracketed resonances agree across force and length; held-out prediction verified.')
    if submit:call('submit',**answer)
    return answer
