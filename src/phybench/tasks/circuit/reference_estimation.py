"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    from phybench.robot_free.reference_recovery import circuit_fit
    (m.emf_v, m.internal_resistance_ohm, m.polarization_ohm_per_a) = circuit_fit(lab, a)
    return encode(tid, m)
