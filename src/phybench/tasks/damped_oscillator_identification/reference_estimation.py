"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    from phybench.robot_free.reference_recovery import oscillator_fit
    (m.natural_frequency_hz, m.damping_ratio, m.feedthrough) = oscillator_fit(lab, a)
    return encode(task, m)
