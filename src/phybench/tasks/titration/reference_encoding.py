"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'titration'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    comp = m.composition
    c = dict(strong=comp.strong_acid_M, weak=comp.weak_acid_M, diprotic=comp.diprotic_acid_M, ka=10 ** (-(comp.weak_pka or 7)), k1=10 ** (-(comp.diprotic_pka1 or 3)), k2=10 ** (-(comp.diprotic_pka2 or 7)))
    step('volume', '75+delivered_ml')
    step('dilution', '25/volume')
    step('balance', 'lambda ph: 10**(-ph)+.1*delivered_ml/volume-1e-14/10**(-ph)-dilution*(strong+weak*ka/(10**(-ph)+ka)+diprotic*(k1*10**(-ph)+2*k1*k2)/(10**(-2*ph)+k1*10**(-ph)+k1*k2))')
    o = {'ph': 'root(balance,-1,15)'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
