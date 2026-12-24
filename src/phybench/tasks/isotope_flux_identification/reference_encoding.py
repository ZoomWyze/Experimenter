"""Task-owned developer reference expression encoding."""
import math
import numpy as np

def encode(m):
    t = 'isotope_flux_identification'
    c = {}
    s = []
    o = {}

    def step(name, expression):
        s.append(dict(name=name, expression=expression))
    from phybench.tasks.isotope_flux_identification.model import predict, TRACERS, CHANNELS
    table = [[np.pad(predict(pattern, channel, m.f, m.r, m.dilution, m.inactive_pentose), (0, 6 - len(CHANNELS[channel][1]))).tolist() for channel in CHANNELS] for pattern in TRACERS]
    return dict(constants=dict(table=table, f=m.f), outputs=dict(mass_fractions='table[tracer_index,channel_index]', oxidative_flux='f'))
    return dict(constants={k: float(v) if isinstance(v, np.floating) else v for (k, v) in c.items()}, steps=s, outputs=o)
