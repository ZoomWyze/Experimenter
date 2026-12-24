"""Exact piecewise-constant stress, small-strain isothermal linear creep.
Compliance 1/MPa, stress MPa, time s; terminal fluidity avoids infinity.
"""
import numpy as np
LENGTH_MM = 50.0
AREA_MM2 = 10.0

class RecoveryModel:

    def __init__(self, seed, difficulty):
        rng = np.random.default_rng(np.random.SeedSequence([seed, 173, 0 if difficulty in ('L1', 'L2') else 1]))
        self.j0 = float(rng.uniform(0.012, 0.022))
        self.j1 = float(rng.uniform(0.025, 0.045))
        self.tau1 = float(rng.uniform(1.4, 3.5))
        self.j2 = self.fluidity = self.tau2 = 0.0
        self.family = 'single_recovery'
        if difficulty in ('L3', 'L4'):
            if rng.integers(2):
                self.family = 'slow_recovery'
                self.j2 = float(rng.uniform(0.018, 0.032))
                self.tau2 = float(rng.uniform(18.0, 38.0))
            else:
                self.family = 'terminal_flow'
                self.fluidity = float(rng.uniform(0.00018, 0.00032))
        self.reset()

    def reset(self):
        self.time = self.stress = self.q1 = self.q2 = self.flow = 0.0

    @property
    def displacement(self):
        return LENGTH_MM * (self.j0 * self.stress + self.q1 + self.q2 + self.flow)

    def set_stress(self, stress):
        self.stress = float(stress)

    def advance(self, seconds):
        self.q1 = self.j1 * self.stress + (self.q1 - self.j1 * self.stress) * np.exp(-seconds / self.tau1)
        if self.tau2:
            self.q2 = self.j2 * self.stress + (self.q2 - self.j2 * self.stress) * np.exp(-seconds / self.tau2)
        self.flow += self.fluidity * self.stress * seconds
        self.time += seconds
        return self.displacement

    def truth(self):
        return dict(response_family=self.family, j0_per_mpa=self.j0, j1_per_mpa=self.j1, tau1_s=self.tau1, j2_per_mpa=self.j2, tau2_s=self.tau2, fluidity_per_mpa_s=self.fluidity)

def predict(parameters, history, time):
    """Independent hereditary convolution; does not read a lab or hidden state."""
    j0, j1, t1, j2, t2, fluidity = parameters
    result = 0.0
    for event_time, delta_stress in history:
        age = time - event_time
        if age < -1e-09:
            continue
        age = max(0.0, age)
        compliance = j0 + j1 * -np.expm1(-age / t1) + fluidity * age
        if t2 > 0:
            compliance += j2 * -np.expm1(-age / t2)
        result += delta_stress * compliance * LENGTH_MM
    return float(result)
