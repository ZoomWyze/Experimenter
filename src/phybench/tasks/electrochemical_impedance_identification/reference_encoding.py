"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'electrochemical_impedance_identification'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    c = dict(rs=m.rs, rct=m.rct, C=m.capacitance_uf, sigma=m.sigma, tau=m.tau)
    step('w', '2*pi*frequency_hz')
    step('arg', 'sqrt(1j*w*tau)')
    step('zw', 'sigma*(1-1j)/sqrt(w)*(tanh(min([real(arg),20])+1j*imag(arg)) if tau>0 else 1)')
    step('z', 'rs+1/(1j*w*C*1e-6+1/(rct+zw))')
    o = dict(real_ohm='real(z)', imag_ohm='imag(z)')
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
