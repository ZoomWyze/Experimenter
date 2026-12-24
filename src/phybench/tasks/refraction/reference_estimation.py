"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    m.cauchy_a = a['cauchy_a']
    m.cauchy_b_um2 = a['cauchy_b_um2']
    return encode(tid, m)
