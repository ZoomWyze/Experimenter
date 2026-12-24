"""Task-owned fitted-reference adapter using displayed readings only."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode
from .model import STOCK, conductivity


def _dual_rk4_batch(t, ester_ml, base_ml, temp_c, fast_fraction, rho, k_ref, ea1, ea2, offset, n_steps=120):
    """Vectorized RK4 for competitive parallel dual-ester saponification."""
    a0 = STOCK * ester_ml / (ester_ml + base_ml)
    b0 = STOCK * base_ml / (ester_ml + base_ml)
    inv_t = 1.0 / 298.15 - 1.0 / (temp_c + 273.15)
    k1 = k_ref * np.exp(ea1 * 1000.0 / 8.314 * inv_t)
    k2 = rho * k_ref * np.exp(ea2 * 1000.0 / 8.314 * inv_t)

    e1 = fast_fraction * a0
    e2 = (1.0 - fast_fraction) * a0
    b = b0.copy()
    dt = t / float(n_steps)

    for _ in range(n_steps):
        k1_e1 = -k1 * e1 * b
        k1_e2 = -k2 * e2 * b
        k1_b = k1_e1 + k1_e2

        e1_2 = e1 + 0.5 * dt * k1_e1
        e2_2 = e2 + 0.5 * dt * k1_e2
        b_2 = b + 0.5 * dt * k1_b
        k2_e1 = -k1 * e1_2 * b_2
        k2_e2 = -k2 * e2_2 * b_2
        k2_b = k2_e1 + k2_e2

        e1_3 = e1 + 0.5 * dt * k2_e1
        e2_3 = e2 + 0.5 * dt * k2_e2
        b_3 = b + 0.5 * dt * k2_b
        k3_e1 = -k1 * e1_3 * b_3
        k3_e2 = -k2 * e2_3 * b_3
        k3_b = k3_e1 + k3_e2

        e1_4 = e1 + dt * k3_e1
        e2_4 = e2 + dt * k3_e2
        b_4 = b + dt * k3_b
        k4_e1 = -k1 * e1_4 * b_4
        k4_e2 = -k2 * e2_4 * b_4
        k4_b = k4_e1 + k4_e2

        e1 = e1 + (dt / 6.0) * (k1_e1 + 2.0 * k2_e1 + 2.0 * k3_e1 + k4_e1)
        e2 = e2 + (dt / 6.0) * (k1_e2 + 2.0 * k2_e2 + 2.0 * k3_e2 + k4_e2)
        b = b + (dt / 6.0) * (k1_b + 2.0 * k2_b + 2.0 * k3_b + k4_b)

    extent = b0 - b
    return (248.6 * b0 - 157.6 * extent) * (1.0 + 0.02 * (temp_c - 25.0)) + offset


def _public_points(lab):
    rows = getattr(lab, 'records', [])
    if not rows:
        return None
    t = np.array([float(r['t']) for r in rows], dtype=float)
    ester = np.array([float(r['ester']) for r in rows], dtype=float)
    base = np.array([float(r['base']) for r in rows], dtype=float)
    temp = np.array([float(r['temp']) for r in rows], dtype=float)
    y = np.array([float(r['value']) for r in rows], dtype=float)
    return t, ester, base, temp, y


def _fit_dual_ester(t, ester, base, temp, y, offset):
    def resid(x):
        f, rho, k_ref, ea1, ea2 = x
        return _dual_rk4_batch(t, ester, base, temp, f, rho, k_ref, ea1, ea2, offset) - y

    lower = np.array([0.2, 0.01, 0.02, 15.0, 20.0], dtype=float)
    upper = np.array([0.9, 0.8, 0.4, 90.0, 120.0], dtype=float)
    starts = (
        np.array([0.55, 0.15, 0.12, 45.0, 65.0], dtype=float),
        np.array([0.45, 0.10, 0.10, 40.0, 60.0], dtype=float),
        np.array([0.65, 0.22, 0.15, 50.0, 75.0], dtype=float),
    )
    best = None
    for x0 in starts:
        res = least_squares(resid, x0, bounds=(lower, upper), x_scale='jac', max_nfev=120)
        if best is None or res.cost < best.cost:
            best = res
        if best.cost < 1e-4:
            break
    return best


def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    ids = {r['id'] for r in lab.standards}
    offset = float(np.median([r['value'] for r in lab.reference_readings() if r['reading_id'] in ids])) - 1.41
    hidden = {k: a[k] for k in ('effective_ester_fraction', 'k_ref', 'activation_energy_kj_mol')}
    hidden['conductivity_offset'] = offset

    points = _public_points(lab)
    if points is not None:
        t, ester, base, temp, y = points
        single_pred = np.array([
            conductivity(
                float(ti), float(ei), float(bi), float(tempi),
                float(a['effective_ester_fraction']),
                float(a['k_ref']),
                float(a['activation_energy_kj_mol']),
                offset,
            )
            for ti, ei, bi, tempi in zip(t, ester, base, temp)
        ], dtype=float)
        single_res = single_pred - y
        single_sse = float(np.sum(single_res * single_res))
        single_max = float(np.max(np.abs(single_res)))

        # Only invoke the higher-order dual-ester model when public displayed
        # residuals exceed the 0.01 mS/cm instrument display division.
        if single_max > 0.01:
            dual = _fit_dual_ester(t, ester, base, temp, y, offset)
            dual_sse = float(np.sum(dual.fun * dual.fun))
            dual_rmse = float(np.sqrt(dual_sse / max(1, len(y))))
            if single_sse > 1e-3 and dual_sse < 0.25 * single_sse and dual_rmse < 0.05:
                f, rho, k_ref, ea1, ea2 = (float(v) for v in dual.x)
                hidden.update(
                    fast_ester_fraction=f,
                    slow_rate_ratio=rho,
                    k_ref=k_ref,
                    activation_energy_kj_mol=ea1,
                    slow_activation_energy_kj_mol=ea2,
                )

    m.hidden = hidden
    return encode(task, m)
