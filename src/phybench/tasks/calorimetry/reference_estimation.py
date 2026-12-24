"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    room = [r['temperature_c'] for r in lab._readings if not r['mixed'] and r['place'] == 'calorimeter']
    m.room_c = float(np.median(room))
    m.mixed_initial_c = a['initial_temperature_c']
    m.delta_t_k = a['delta_t_k']
    m.delta_h_kj_per_mol = a['delta_h_kj_per_mol']
    m.heat_loss_per_s = a['heat_loss_per_s']
    m.slow_fraction = a['slow_fraction']
    return encode(tid, m)
