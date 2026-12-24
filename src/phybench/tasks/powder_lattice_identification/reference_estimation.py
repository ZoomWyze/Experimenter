"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    m.a = a['a_nm']
    m.c = a['c_nm']
    m.offset = a['zero_deg']
    m.centering = a['centering']
    return encode(task, m)
