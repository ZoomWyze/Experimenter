"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_additional(tid, a, lab):
    m = types.SimpleNamespace()
    x = np.arange(25) / 24
    n = np.arange(1, 7)
    basis = np.sin(np.pi * np.outer(x, n))

    def residual(p):
        (mu, d, D) = (p[0] * 0.001, p[1], p[2] * 0.001)
        res = []
        for row in lab.records:
            ratio = row['frequency'] / (np.sqrt(row['force'] / mu) / (2 * row['length']))
            q = row['drive'] * np.sin(np.pi * n * 0.12) / (n * n + D * np.pi ** 2 / (row['force'] * row['length'] ** 2) * n ** 4 - ratio ** 2 + 2j * d * n * ratio)
            delta = basis @ q - (np.array(row['y0']) - 1j * np.array(row['y90']))
            res.extend(delta.real)
            res.extend(delta.imag)
        return res
    fit = least_squares(residual, [a['linear_density_kg_m'] * 1000, 0.04, a['bending_rigidity_nm2'] * 1000], bounds=([0.5, 0.005, 0], [3, 0.2, 20]), max_nfev=200, x_scale='jac')
    m.mu = float(fit.x[0] * 0.001)
    m.damping = float(fit.x[1])
    m.bending_rigidity_nm2 = float(fit.x[2] * 0.001)
    return encode(tid, m)
