"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    m.h_over_e = a['h_over_e']
    m.phi_eV = a['phi_eV']
    m.space_charge = a['space_charge']
    return encode(task, m)
