"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'opamp_distortion_diagnosis'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    p = m.initial_parameters
    c = dict(g=p['gain'], a=p['gain'] / (2 * math.pi * p['ft']), b=1 / (2 * math.pi * p['extra_pole_hz']) if p['extra_pole_hz'] else 0)
    step('H', 'g/(1+2j*pi*frequency_hz*a)/(1+2j*pi*frequency_hz*b)')
    c.update(pos=p['positive'], neg=p['negative'], sr=p['sr'], module={'normal': 0, 'slow_opamp': 1, 'feedback': 2, 'supply': 3, 'frequency_dependent_feedback': 2}[m.fault])
    o = dict(gain='abs(H)', phase_deg='atan2(imag(H),real(H))*180/pi', positive_rail_v='pos', negative_rail_v='neg', slew_rate_v_per_us='sr', clipping_limits_v='[neg+2,pos-2]', fault_module='module')
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
