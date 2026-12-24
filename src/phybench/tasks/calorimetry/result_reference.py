"""Observation-based development reference; visual access is a CPU display oracle."""
import numpy as np
from scipy.optimize import least_squares


def solve(lab):
    def call(name, **kw):
        result = getattr(lab, name)(**kw)
        if not result['success']:
            raise RuntimeError(result['message'])
        return lab.readings[-1]['temperature_c']
    room = call('place_thermometer', place='calorimeter')
    acid = call('place_thermometer', place='acid')
    base = call('place_thermometer', place='base')
    initial = (acid+base)/2
    call('mix')
    times = np.array([4,8,12,20,30,45,65,90,130,180,240,300.])
    measured = []
    elapsed = 0.
    for t in times:
        values = [call('wait', seconds=float(t-elapsed))]
        # Two disturbances can fall in one group where acquisition blocks meet.
        values += [call('place_thermometer', place='calorimeter') for _ in range(4)]
        measured.append(float(np.median(values)))
        elapsed = t
    def curve(x):
        rise,k,slow = x
        cooling = np.exp(-k*times)
        def release(tau):
            return (cooling-np.exp(-times/tau))/(1-k*tau)
        return room+(initial-room)*cooling+rise*((1-slow)*release(8)+slow*release(45))
    fit = least_squares(lambda x:curve(x)-measured, [6.8,.002,.2],
                        bounds=([4.,.0002,0.],[10.,.012,.8]))
    rise,k,slow = map(float, fit.x)
    if slow < .08:
        slow = 0.
        fit = least_squares(lambda x:curve([*x,0.])-measured, [rise,k],
                            bounds=([4.,.0002],[10.,.012]))
        rise,k = map(float, fit.x)
    return lab.submit(initial_temperature_c=initial,max_temperature_c=initial+rise,
                      delta_t_k=rise,delta_h_kj_per_mol=-8.36*rise,heat_loss_per_s=k,
                      heat_loss_regime='enhanced' if slow else 'baseline',slow_fraction=slow)
