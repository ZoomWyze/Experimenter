"""Declared planar-electrode small-signal response; no microscopic uniqueness claim."""
import numpy as np

def impedance(frequency, rs, rct, capacitance_uf, sigma, tau=0.0):
    w = 2 * np.pi * np.asarray(frequency, dtype=float)
    zw = sigma * (1 - 1j) / np.sqrt(w)
    if tau > 0:
        argument = np.sqrt(1j * w * tau)
        zw = zw * np.tanh(np.minimum(argument.real, 20) + 1j * argument.imag)
    return rs + 1 / (1j * w * capacitance_uf * 1e-06 + 1 / (rct + zw))

class ImpedanceModel:

    def __init__(self, seed, difficulty):
        r = np.random.default_rng(np.random.SeedSequence([seed, 71401]))
        self.rs = float(r.uniform(12, 35))
        self.rct = float(r.uniform(130, 350))
        self.capacitance_uf = float(r.uniform(25, 90))
        self.sigma = float(r.uniform(70, 160))
        self.tau = 0.0
        if difficulty in ('L3', 'L4'):
            h = np.random.default_rng(np.random.SeedSequence([seed, 71403]))
            self.tau = float(h.uniform(0.6, 4.0))
        self.anomaly_sign = float(r.choice([-1, 1]))

    def response(self, f):
        return impedance(f, self.rs, self.rct, self.capacitance_uf, self.sigma, self.tau)

    def truth(self):
        return dict(rs=self.rs, rct=self.rct, capacitance_uf=self.capacitance_uf, sigma=self.sigma, tau=self.tau, model_class='finite_transmissive' if self.tau else 'semi_infinite')
