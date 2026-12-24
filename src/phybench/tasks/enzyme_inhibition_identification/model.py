"""Integrated reversible enzyme inhibition, fixed pH and 25 C; units mM, min."""
import numpy as np

def product(substrate, inhibitor, seconds, vmax, km, ki, rho, ks=float('inf')):
    s = np.asarray(substrate, dtype=float)
    i = np.asarray(inhibitor, dtype=float)
    t = np.asarray(seconds, dtype=float) / 60
    a = km * (1 + i / ki) / (1 + rho * i / ki)
    b = 1.0
    low = np.zeros(np.broadcast_shapes(s.shape, i.shape, t.shape))
    high = np.broadcast_to(s, low.shape).copy()
    for _ in range(45):
        p = (low + high) / 2
        elapsed = a * np.log(s / np.maximum(s - p, 1e-15)) + b * p + (s * p - p * p / 2) / ks
        low = np.where(elapsed < vmax * t, p, low)
        high = np.where(elapsed >= vmax * t, p, high)
    return (low + high) / 2

class EnzymeModel:

    def __init__(self, seed, difficulty):
        r = np.random.default_rng(np.random.SeedSequence([seed, 71301]))
        self.vmax = float(r.uniform(0.012, 0.028))
        self.km = float(r.uniform(0.25, 0.75))
        self.ki = float(r.uniform(0.25, 0.75))
        self.rho = 0.0
        self.gain = float(r.uniform(8.0, 12.0))
        self.blank = float(r.uniform(0.01, 0.03))
        if difficulty in ('L3', 'L4'):
            h = np.random.default_rng(np.random.SeedSequence([seed, 71303]))
            self.rho = float(h.uniform(0.2, 0.5))
        self.anomaly_sign = float(r.choice([-1, 1]))
        self.ks = float(r.uniform(0.7, 3.0))

    def absorbance(self, s, i, t):
        return self.blank + self.gain * product(s, i, t, self.vmax, self.km, self.ki, self.rho, self.ks)

    def truth(self):
        return dict(vmax=self.vmax, km=self.km, ki=self.ki, rho=self.rho, ks=self.ks, model_class='partial_competitive' if self.rho else 'competitive')
