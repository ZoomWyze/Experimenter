"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'michelson_refractivity_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    c = dict(A=m.coefficient, B=m.window_term)
    o = {'fringe_count': '.04*A/632.8e-9*(pressure_kpa/100)*293.15/(temperature_c+273.15)+B*(pressure_kpa/100)**2'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
