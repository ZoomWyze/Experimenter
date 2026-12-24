"""Conservative three-cell packed bed: competitive Langmuir/LDF exchange.
Concentration mmol/L, loading mmol/g, flow L/min, time min; no reactions.
Each cell has .01 L mobile liquid and .05 g solid.
"""
import numpy as np
from scipy.integrate import solve_ivp
VOLUME = 0.01
MASS = 0.05
PARAMETERS = ('capacity', 'affinity_a', 'affinity_b', 'fast_rate', 'slow_fraction', 'slow_rate')

def transport_rhs(y, parameters, feed_a, feed_b, flow):
    """Scalar form of the same conservative equations; no transient small arrays."""
    q, ba, bb, k, fraction, ks = parameters
    result = np.empty_like(y)
    for cell in range(3):
        i = 2 * cell
        ca = max(y[i], 0.0)
        cb = max(y[i + 1], 0.0)
        denominator = 1 + ba * ca + bb * cb
        for species in range(2):
            index = i + species
            target = q * (ba * ca if species == 0 else bb * cb) / denominator
            df = k * (target - y[6 + index])
            ds = ks * (target - y[12 + index]) if fraction else 0.0
            upstream = (feed_a if species == 0 else feed_b) if cell == 0 else y[index - 2]
            result[index] = flow / VOLUME * (upstream - y[index]) - MASS / VOLUME * ((1 - fraction) * df + fraction * ds)
            result[6 + index] = df
            result[12 + index] = ds
    return result
try:
    from numba import njit
    _transport_rhs = njit(cache=True)(transport_rhs)
except (ImportError, SystemError, OSError):
    _transport_rhs = transport_rhs

def equilibrium(parameters, concentration):
    q, ba, bb, _, _, _ = parameters
    bc = np.asarray(concentration) * np.array([ba, bb])
    return q * bc / (1 + bc.sum(axis=-1, keepdims=True))

def advance(parameters, state, feed_a, feed_b, flow, duration, points=None):
    p = np.asarray(parameters, dtype=float)

    def rhs(t, y):
        return _transport_rhs(y, p, feed_a, feed_b, flow)
    times = np.asarray(points if points is not None else [0.125, 0.25, 0.5, 0.75, 1.0]) * duration
    sol = solve_ivp(rhs, (0, duration), np.asarray(state).ravel(), t_eval=times, method='LSODA', rtol=2e-07, atol=1e-09)
    if not sol.success:
        raise ValueError('transport integration failed')
    states = sol.y.T.reshape(-1, 3, 3, 2)
    return (times, states[:, 0, -1, :], states[-1])

class Model:

    def __init__(self, seed, difficulty):
        r = np.random.default_rng(np.random.SeedSequence([seed, 111101]))
        self.parameters = np.array([r.uniform(0.65, 0.95), r.uniform(1.5, 3.0), r.uniform(4.0, 7.0), r.uniform(0.6, 1.1), 0.0, 0.0])
        if difficulty in ('L3', 'L4'):
            self.parameters[4:] = [r.uniform(0.25, 0.45), r.uniform(0.035, 0.075)]

    def truth(self):
        return dict(zip(PARAMETERS, map(float, self.parameters)), mechanism='dual_domain' if self.parameters[4] else 'single_domain')
