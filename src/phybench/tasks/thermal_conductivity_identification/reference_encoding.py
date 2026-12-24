"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'thermal_conductivity_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    c = dict(area=math.pi * 0.01 ** 2, a=m.kappa, b=m.kappa_1 or 1.0, d=m.kappa_2 or 1.0, alpha=m.alpha, composite=int(m.model_class == 'composite'))
    step('x', '(200-position_mm)*.001')
    step('v', 'power_w*x/(area*a)')
    o = {'temperature_c': '20+power_w/area*(min([x,.1])/d+max([0,x-.1])/b) if composite else 20+2*v/(1+sqrt(1+2*alpha*v))'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
