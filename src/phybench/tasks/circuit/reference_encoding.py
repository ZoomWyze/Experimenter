"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'circuit'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    c = dict(E=m.emf_v, r=m.internal_resistance_ohm, k=m.polarization_ohm_per_a)
    step('R', 'resistance_ohm+r+.1')
    step('I', '2*E/(R+sqrt(R**2+4*k*E)) if closed else 0')
    o = dict(current_a='I', voltage_v='E-r*I-k*I**2', emf_v='E', internal_resistance_ohm='r')
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
