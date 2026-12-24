"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    coeff = a['inverse_gain_squared_coefficients']
    t = a['phase_time_constants_s']
    return dict(constants=dict(c=coeff, t=t, pos=a['positive_rail_v'], neg=a['negative_rail_v'], sr=a['slew_rate_v_per_us'], clips=a['clipping_limits_v'], module={'normal': 0, 'slow_opamp': 1, 'feedback': 2, 'supply': 3, 'frequency_dependent_feedback': 2}[a['fault']]), outputs=dict(gain='1/sqrt(c[0]+c[1]*(frequency_hz/10000)**2+c[2]*(frequency_hz/10000)**4)', phase_deg='-sum(atan(2*pi*frequency_hz*t))*180/pi', positive_rail_v='pos', negative_rail_v='neg', slew_rate_v_per_us='sr', clipping_limits_v='clips', fault_module='module'))
    return encode(task, m)
