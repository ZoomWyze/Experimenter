"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    from phybench.tasks.isotope_flux_identification.model import predict, TRACERS, CHANNELS
    table = [[np.pad(predict(pattern, channel, a['ox_flux'], a['reverse_flux'], a['feed_dilution'], a['inactive_pentose']), (0, 7 - len(CHANNELS[channel][1]) - 1)).tolist() for channel in CHANNELS] for pattern in TRACERS]
    return dict(constants=dict(table=table, f=a['ox_flux']), outputs=dict(mass_fractions='table[tracer_index,channel_index]', oxidative_flux='f'))
    return encode(tid, m)
