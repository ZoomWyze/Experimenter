"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'coupled_mode_identification'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    (a, b, d, e, f) = m.parameters
    c = dict(K=[[a + d, -d, 0], [-d, b + d + e, -e], [0, -e, f + e]])
    step('w', '2*pi*frequency_hz')
    step('M', '[[.25+added_mass_kg,0,0],[0,.30,0],[0,0,.18]]')
    step('z', '1000*solve(K+(-w*w+1j*w*.1)*M,[force_n if drive==0 else 0,force_n if drive==1 else 0,0])')
    o = dict(x1_in_phase='real(z[0])', x1_quadrature='imag(z[0])', x2_in_phase='real(z[1])', x2_quadrature='imag(z[1])')
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
