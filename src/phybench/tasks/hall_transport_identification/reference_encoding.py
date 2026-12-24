"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode_original(m):
    tid = 'hall_transport_identification'
    c = {}
    s = []
    o = {}

    def step(name, text):
        s.append(dict(name=name, expression=text))
    p = m.parameters
    c = dict(n=np.array([p['density_fast'], p['density_slow'], p['density_middle']]) * 1e+20, u=[p['mobility_fast'], p['mobility_slow'], p['mobility_middle']], signs=[-1, -1 if p['carrier_family'] == 'two_electron' else 1, -1], mix=p['contact_mix'], offset=p['offset_mv'])
    step('xx', '1.602176634e-19*sum(n*u/(1+(u*field_t)**2))')
    step('xy', '1.602176634e-19*field_t*sum(signs*n*u**2/(1+(u*field_t)**2))')
    step('vx', 'current_ma*3*xx/(xx*xx+xy*xy)/.0005')
    o = dict(longitudinal_mv='vx', transverse_mv='current_ma*xy/(xx*xx+xy*xy)/.0005+mix*vx+offset')
    c = {k: v.tolist() if isinstance(v, np.ndarray) else v for (k, v) in c.items()}
    return dict(constants=c, steps=s, outputs=o)

def encode(m):
    return encode_original(m)
