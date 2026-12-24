"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    for k in ('rs', 'rct', 'capacitance_uf', 'sigma', 'tau'):
        setattr(m, k, a[k])
    return encode(tid, m)
