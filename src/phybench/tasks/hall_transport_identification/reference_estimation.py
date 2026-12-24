"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    m.parameters = {k: a[k] for k in ('carrier_family', 'density_fast', 'density_slow', 'density_middle', 'mobility_fast', 'mobility_slow', 'mobility_middle', 'contact_mix', 'offset_mv')}
    return encode(task, m)
