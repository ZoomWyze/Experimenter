"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'powder_lattice_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    c = dict(a=m.a, b=m.c, z=m.offset, primitive=int(m.centering == 'P'))
    o = dict(inverse_d2_nm2='(h*h+k*k)/a**2+l*l/b**2', allowed='1 if primitive or (h+k+l)%2==0 else 0', zero_deg='z')
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
