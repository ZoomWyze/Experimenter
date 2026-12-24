"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    m.slit_separation_mm = a['separation_mm']
    m.slit_width_mm = a['width_mm']
    m.phase_offset_rad = a['phase_offset_rad']
    return encode(task, m)
