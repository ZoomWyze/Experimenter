"""Finite-domain integer-ratio fits to genuine public detector samples."""
import numpy as np
from scipy.optimize import least_squares
ALLOWANCE = .0065

def feasibility(x, observed, ratio, lo, hi, width):
    """Certify exclusions over the full width interval; unresolved is never rejection.

    sinc(a*x)=integral_0^1 cos(pi*a*x*t)dt gives |dI/da|<=pi*(ratio+1)*|x|.
    Each interval is excluded only when a displayed sample violates its budget
    even after this conservative derivative bound over the entire interval.
    """
    def prediction(a):
        return np.sinc(a[:,None]*x)**2*np.cos(np.pi*ratio*a[:,None]*x)**2
    if np.max(abs(prediction(np.array([width]))[0]-observed))<=ALLOWANCE+1e-12:
        return 'feasible',width
    low,high=np.array([lo]),np.array([hi]);derivative=np.pi*(ratio+1)*abs(x)
    for _ in range(34):
        center=(low+high)/2;half=(high-low)/2
        residual=abs(prediction(center)-observed)
        found=np.where(np.max(residual,axis=1)<=ALLOWANCE+1e-12)[0]
        if len(found):return 'feasible',float(center[found[np.argmin(np.sum(residual[found]**2,axis=1))]])
        possible=np.all(residual<=ALLOWANCE+half[:,None]*derivative+1e-12,axis=1)
        if not np.any(possible):return 'infeasible',width
        low,high,center=low[possible],high[possible],center[possible]
        if np.max(high-low)<1e-10 or len(low)>4096:return 'unresolved',width
        low,high=np.r_[low,center],np.r_[center,high]
    return 'unresolved',width

def value(position_mm, wavelength_nm, distance_m, parameters):
    d, a = parameters
    y = np.asarray(position_mm, dtype=float) * .001
    s = y / np.sqrt(float(distance_m) ** 2 + y * y)
    x = s / (float(wavelength_nm) * 1e-9) * .001
    return np.sinc(a * x) ** 2 * np.cos(np.pi * d * x) ** 2

def fit(points, ratios=range(3, 13)):
    x = np.array([p['position_mm'] * .001 for p in points])
    x = x / np.sqrt(np.array([p['distance_m'] for p in points]) ** 2 + x * x)
    x = x / (np.array([p['wavelength_nm'] for p in points]) * 1e-9) * .001
    observed = np.array([p['value'] for p in points])
    def prediction(d, a): return np.sinc(a * x) ** 2 * np.cos(np.pi * d * x) ** 2
    candidates = []
    for ratio in ratios:
        lo, hi = max(.08, .30 / ratio), min(.18, 1.40 / ratio)
        if lo >= hi: continue
        grid = np.linspace(lo, hi, int(np.ceil((hi - lo) / .0002)) + 1)
        predicted = np.sinc(grid[:, None] * x) ** 2 * np.cos(np.pi * ratio * grid[:, None] * x) ** 2
        losses = np.sum((predicted - observed) ** 2, axis=1)
        # Refine all grid-local minima across the disclosed domain, without hidden initialization.
        local = np.where((losses <= np.r_[np.inf, losses[:-1]]) & (losses <= np.r_[losses[1:], np.inf]))[0]
        fits = []
        for j in local:
            lower, upper = grid[max(j - 1, 0)], grid[min(j + 1, len(grid) - 1)]
            if lower == upper: continue
            r = least_squares(lambda a: (prediction(ratio * a[0], a[0]) - observed) / ALLOWANCE,
                [min(max(grid[j], lower + 1e-12), upper - 1e-12)], bounds=([lower], [upper]),
                ftol=1e-10, xtol=1e-10, gtol=1e-10, max_nfev=40)
            fits.append(r)
        r = min(fits, key=lambda r: float(r.fun @ r.fun))
        status,a=feasibility(x,observed,ratio,lo,hi,float(r.x[0]));p=np.array([ratio*a,a])
        residual=(prediction(*p)-observed)/ALLOWANCE
        candidates.append(dict(ratio=ratio,parameters=p.tolist(),loss=float(residual@residual),feasibility=status,
            max_normalized_residual=float(np.max(np.abs(residual)))))
    feasible=[c for c in candidates if c['feasibility']=='feasible']
    best = min(feasible or candidates, key=lambda r: r['loss']); p = np.array(best['parameters'])
    jac = np.column_stack([(prediction(*(p + np.eye(2)[i] * 1e-6)) - prediction(*(p - np.eye(2)[i] * 1e-6))) /
                           (2e-6 * ALLOWANCE) for i in range(2)])
    bounds = np.abs(np.linalg.pinv(jac)) @ np.ones(len(points))
    return {**best, 'linear_bounds': bounds.tolist(), 'rank': int(np.linalg.matrix_rank(jac)),
        'feasible_ratios': [c['ratio'] for c in candidates if c['feasibility']!='infeasible'], 'candidates': candidates}

def predicted_bound(position, wavelength, distance, estimate):
    p = np.array(estimate['parameters']); derivatives = []
    for i in range(2):
        delta = np.eye(2)[i] * 1e-6
        derivatives.append(abs(float(value(position, wavelength, distance, p + delta) -
                                     value(position, wavelength, distance, p - delta))) / 2e-6)
    return float(np.dot(derivatives, estimate['linear_bounds']))
