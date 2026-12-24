"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'string_resonance_identification'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    c = dict(mu=m.mu, d=m.damping, D=m.bending_rigidity_nm2, n=[1, 2, 3, 4, 5, 6], x=(np.arange(25) / 24)[:, None].tolist())
    step('ratio', 'frequency_hz/(sqrt(tension_n/mu)/(2*length_m))')
    step('q', 'drive_mm*sin(n*pi*.12)/(n*n+D*pi*pi/(tension_n*length_m**2)*n**4-ratio**2+2j*d*n*ratio)')
    step('y', 'sin(pi*x*n)@q')
    o = dict(phase0_mm='real(y)', phase90_mm='-imag(y)', linear_density_kg_m='mu')
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
