"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    from phybench.tasks.titration.model import AcidComposition
    family = a['model_family']
    v = a['acid_concentration_M']
    p = a['pka_values']
    w = a.get('second_component_concentration_M') or 0.0
    points = []
    for sample in lab.samples:
        initial = sample['initial_reading_ml']
        points.append((0.0, sample['initial_ph_display']))
        points.extend(((row['burette_reading_ml'] - initial, row['ph_display']) for row in sample['readings']))
    volumes = np.array([v for (v, y) in points])
    observed = np.array([y for (v, y) in points])

    def curve(x, volumes):
        (strong, weak, dip, ka, k1, k2) = (x[0], 0.0, 0.0, 1e-07, 0.001, 1e-07) if family == 'strong_monoprotic' else (0.0, x[0], 0.0, 10 ** (-x[1]), 0.001, 1e-07) if family == 'weak_monoprotic' else (0.0, 0.0, x[0], 1e-07, 10 ** (-x[1]), 10 ** (-x[2])) if family == 'diprotic' else (x[0], x[1], 0.0, 10 ** (-x[2]), 0.001, 1e-07)
        low = np.full(len(volumes), -1.0)
        high = np.full(len(volumes), 15.0)
        for _ in range(55):
            mid = (low + high) / 2
            h = 10 ** (-mid)
            balance = h + 0.1 * volumes / (75 + volumes) - 1e-14 / h - 25 / (75 + volumes) * (strong + weak * ka / (h + ka) + dip * (k1 * h + 2 * k1 * k2) / (h * h + k1 * h + k1 * k2))
            low = np.where(balance > 0, mid, low)
            high = np.where(balance > 0, high, mid)
        return (low + high) / 2
    x0 = [v] if family == 'strong_monoprotic' else [v, *p] if family in ('weak_monoprotic', 'diprotic') else [v, w, *p]
    low = [0.001] if family == 'strong_monoprotic' else [0.001, 0.0] if family == 'weak_monoprotic' else [0.001, 0.0, 0.0] if family == 'diprotic' else [0.001, 0.001, 0.0]
    high = [0.3] if family == 'strong_monoprotic' else [0.3, 14.0] if family == 'weak_monoprotic' else [0.3, 14.0, 14.0] if family == 'diprotic' else [0.3, 0.3, 14.0]

    def residual(x):
        scale = np.maximum(0.005, abs(curve(x, volumes + 0.01) - curve(x, np.maximum(0, volumes - 0.01))) / 2)
        return (curve(x, volumes) - observed) / scale
    fit = least_squares(residual, x0, bounds=(low, high), loss='soft_l1', f_scale=1.0, max_nfev=200, x_scale='jac', diff_step=1e-05)
    x = fit.x
    v = float(x[0])
    if family in ('weak_monoprotic', 'diprotic'):
        p = list(x[1:])
    elif family == 'strong_weak_mixture':
        w = float(x[1])
        p = [float(x[2])]
    kw = {'strong_acid_M': v} if family == 'strong_monoprotic' else {'weak_acid_M': v, 'weak_pka': p[0]} if family == 'weak_monoprotic' else {'diprotic_acid_M': v, 'diprotic_pka1': p[0], 'diprotic_pka2': p[1]} if family == 'diprotic' else {'strong_acid_M': v, 'weak_acid_M': w, 'weak_pka': p[0]}
    m.composition = AcidComposition(family, **kw)
    return encode(task, m)
