"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'damped_oscillator_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    c = dict(f=m.natural_frequency_hz, z=m.damping_ratio, a=m.feedthrough)
    step('r', 'frequency_hz/f')
    step('H', '1/(1-r*r+2j*z*r)+a')
    o = dict(amplitude_mm='drive_mm*abs(H)', phase_deg='-atan2(imag(H),real(H))*180/pi', decay_mm='exp(-z*2*pi*f*time_s)')
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
