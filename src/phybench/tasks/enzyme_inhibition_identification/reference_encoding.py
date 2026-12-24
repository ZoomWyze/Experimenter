"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'enzyme_inhibition_identification'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    c = dict(v=m.vmax, km=m.km, ki=m.ki, rho=m.rho, ks=m.ks, g=m.gain, b=m.blank)
    step('a', 'km*(1+inhibitor_mm/ki)/(1+rho*inhibitor_mm/ki)')
    step('p', '0 if time_s==0 else root(lambda p: a*log(substrate_mm/max([substrate_mm-p,1e-15]))+p+(substrate_mm*p-p*p/2)/ks-v*time_s/60,0,substrate_mm)')
    o = dict(absorbance='b+g*p')
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
