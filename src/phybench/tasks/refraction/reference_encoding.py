"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'refraction'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    c = dict(a=m.cauchy_a, b=m.cauchy_b_um2)
    o = dict(refractive_index='a+b/(wavelength_nm/1000)**2')
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
