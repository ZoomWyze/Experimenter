"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    for k in ('vmax', 'km', 'ki', 'rho', 'ks'):
        setattr(m, k, a[k])
    rows = [r for r in lab.reference_readings() if 'concentration_mM' in r]
    (gain, blank) = np.linalg.lstsq(np.array([[r['concentration_mM'], 1.0] for r in rows]), np.array([r['value'] for r in rows]), rcond=None)[0]
    m.gain = float(gain)
    m.blank = float(blank)
    return encode(tid, m)
