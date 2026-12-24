"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    m.parameters = {k: a[k] for k in ('rho_upper', 'rho_lower', 'depth_m', 'dip_deg')}
    m.offset_mv = a['offset_mv']
    return encode(task, m)
