"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    for (k, field) in dict(j0='j0_per_mpa', j1='j1_per_mpa', tau1='tau1_s', j2='j2_per_mpa', tau2='tau2_s', fluidity='fluidity_per_mpa_s').items():
        setattr(m, k, a[field])
    return encode(task, m)
