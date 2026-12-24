"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    from phybench.tasks.coupled_mode_identification.model import stiffness, response
    p = [a[k] for k in ('k1_n_m', 'k2_n_m', 'k12_n_m', 'k23_n_m', 'k3_n_m')]
    lab.set_drive(1)
    for added in (0.0, 0.1):
        lab.set_added_mass(added)
        mass = np.array([0.25 + added, 0.3, 0.18])
        matrix = stiffness(p)
        frequencies = np.sqrt(np.maximum(0, np.linalg.eigvals(matrix / mass[:, None]).real)) / (2 * np.pi)
        for f in frequencies:
            if 0.3 < f < 3:
                lab.set_frequency(float(f))
                for _ in range(3):
                    r = lab.acquire()
                    assert r['success'], r
    displays = {row['reading_id']: row['value'] for row in lab.reference_readings()}
    groups = {}
    for event in lab.events:
        group = groups.setdefault(tuple(event['settings'].items()), [])
        group.append([displays[rid] for rid in event['reading_ids']])
    data = []
    for (setting, readings) in groups.items():
        values = np.median(readings, axis=0)
        values[2] = np.min(np.asarray(readings)[:, 2])
        data.append((dict(setting), values))
    active = 5 if p[3] > 0 else 3

    def expand(x):
        return list(x) if active == 5 else list(x) + [0.0, 1.0]

    def residual(x):
        values = []
        for (setting, actual) in data:
            z = response(expand(x), **setting)
            values.extend(np.array([z[0].real, z[0].imag, z[1].real, z[1].imag]) - actual)
        return values
    fit = least_squares(residual, p[:active], bounds=([1.0, 1.0, 0.1, 0.1, 0.1][:active], [50.0, 50.0, 25.0, 25.0, 30.0][:active]), max_nfev=300, x_scale='jac', xtol=1e-13, ftol=1e-13, gtol=1e-13)
    m.parameters = expand(fit.x)
    return encode(tid, m)
