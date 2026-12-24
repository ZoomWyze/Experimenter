"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'competitive_adsorption_identification'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    (Q, ba, bb, k, f, ks) = m.parameters
    c = dict(Q=Q, aff=[ba, bb], k=k, f=f, ks=ks, initial=np.zeros((3, 3, 2)).tolist())
    step('target', 'lambda y: Q*aff*clip(y[0],0,1e9)/transpose(stack([1+sum(aff*clip(y[0],0,1e9),1)]))')
    step('rhs', 'lambda y,row: (lambda fast,slow: stack([row[2]/.01*(stack([[row[0],row[1]],y[0,0],y[0,1]])-y[0])-5*((1-f)*fast+f*slow),fast,slow]))(k*(target(y)-y[1]),ks*(target(y)-y[2]))')
    step('state', 'fold(lambda y,row: integrate(lambda t,z: rhs(z,row),y,row[3],256),initial,history)')
    o = dict(effluent_a='state[0,2,0]', effluent_b='state[0,2,1]')
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
