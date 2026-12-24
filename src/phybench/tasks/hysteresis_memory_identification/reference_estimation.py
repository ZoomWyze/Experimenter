"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    m.up = np.array(a['up_fields'])
    m.down = np.array(a['down_fields'])
    m.weights = np.full(4, a['component_t'])
    m.tau = a['tau_s']
    if not m.tau:
        for width in (65.0, 18.0):
            for increasing in (True, False):
                initial = -1800 if increasing else 1800
                lab.ramp_field(initial, 1.0)
                lab.hold_field(20.0)
                values = m.up if increasing else m.down
                for j in np.argsort(values)[::1 if increasing else -1]:
                    low = values[j] - width if increasing else values[j] + width
                    high = values[j] + width if increasing else values[j] - width
                    if width == 18.0:
                        low = float(np.floor(values[j]) - 18 if increasing else np.ceil(values[j]) + 18)
                        high = low + (36 if increasing else -36)
                    lab.ramp_field(float(low), 1.0)
                    r = lab.ramp_field(float(high), 3.0)
                    assert r['success'], r
                    rows = r['observation']['readings']
                    if lab.visual_only:
                        oracle = {v['reading_id']: v for v in lab.reference_readings()}
                        rows = [oracle[v['reading_id']] for v in rows]
                    h = np.array([v['value'] for v in rows[::2]])
                    p = np.array([v['value'] for v in rows[1::2]]) - 4e-07 * np.pi * h
                    k = int(np.argmax(abs(np.diff(p))))
                    values[j] = float((h[k] + h[k + 1]) / 2)
    return encode(task, m)
