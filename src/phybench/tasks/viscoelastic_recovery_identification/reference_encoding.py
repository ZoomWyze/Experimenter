"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'viscoelastic_recovery_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    c = dict(a=m.j0, b=m.j1, t=m.tau1, d=m.j2, u=m.tau2, f=m.fluidity)
    step('nextstate', 'lambda st,row: [b*row[0]/10+(st[0]-b*row[0]/10)*exp(-row[1]/t),d*row[0]/10+(st[1]-d*row[0]/10)*exp(-row[1]/u) if u>0 else 0,st[2]+f*row[0]/10*row[1],row[0]]')
    step('state', 'fold(nextstate,[0,0,0,0],history)')
    o = {'extension_mm': '50*(a*state[3]/10+sum(state[:3]))'}
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
