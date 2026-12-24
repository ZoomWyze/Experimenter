"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    m.parameters = a['parameters']
    return encode(tid, m)
