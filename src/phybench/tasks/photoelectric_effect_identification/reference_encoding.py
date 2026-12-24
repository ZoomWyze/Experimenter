"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'photoelectric_effect_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    c = dict(a=m.h_over_e, b=m.phi_eV, d=m.space_charge)
    o = {'stopping_potential_v': 'a*frequency_hz-b-d*sqrt(intensity)'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
