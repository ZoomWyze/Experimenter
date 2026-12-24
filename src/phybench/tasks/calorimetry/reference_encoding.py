"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'calorimetry'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    c = dict(room=m.room_c, initial=m.mixed_initial_c, rise=m.delta_t_k, k=m.heat_loss_per_s, slow=m.slow_fraction, H=m.delta_h_kj_per_mol)
    step('cool', 'exp(-k*time_s)')
    o = dict(temperature_c='room+(initial-room)*cool+rise*((1-slow)*(cool-exp(-time_s/8))/(1-k*8)+slow*(cool-exp(-time_s/45))/(1-k*45))', enthalpy_kj_mol='H')
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
