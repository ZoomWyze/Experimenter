"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    for (k, default) in dict(model_class='uniform', kappa=1.0, kappa_1=1.0, kappa_2=1.0, alpha=0.0).items():
        setattr(m, k, a.get(k, default) or default)
    return encode(task, m)
