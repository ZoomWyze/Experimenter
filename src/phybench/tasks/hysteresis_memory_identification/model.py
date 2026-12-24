"""Exact finite-relay history model with optional effective relaxation; H A/m, B T."""
import math
import numpy as np
MU0 = 4e-07 * math.pi

class HysteresisModel:

    def __init__(self, seed, difficulty):
        r = np.random.default_rng(np.random.SeedSequence([seed, 82101]))
        self.up = np.sort(r.uniform(180, 1200, 4))
        while min(np.diff(self.up)) < 130:
            self.up = np.sort(r.uniform(180, 1200, 4))
        down = np.sort(r.uniform(-1200, -180, 4))
        while min(np.diff(down)) < 130:
            down = np.sort(r.uniform(-1200, -180, 4))
        self.down = r.permutation(down)
        self.weights = np.full(4, float(r.uniform(0.055, 0.085)))
        self.tau = float(np.random.default_rng(np.random.SeedSequence([seed, 82103])).uniform(0.3, 1.4)) if difficulty in ('L3', 'L4') else 0.0
        self.h = -1800.0
        self.time = 0.0
        self.states = -np.ones(4)
        self.polarization = -float(sum(self.weights))

    def advance(self, target, duration):
        start, elapsed = (self.h, 0.0)
        switches = []
        if target > start:
            switches = [(duration * (v - start) / (target - start), i, 1.0) for i, v in enumerate(self.up) if start < v <= target and self.states[i] < 0]
        elif target < start:
            switches = [(duration * (v - start) / (target - start), i, -1.0) for i, v in enumerate(self.down) if target <= v < start and self.states[i] > 0]
        for t, i, value in sorted(switches):
            self._relax(t - elapsed)
            self.states[i] = value
            if not self.tau:
                self.polarization = float(self.weights @ self.states)
            elapsed = t
        self._relax(duration - elapsed)
        self.h = float(target)
        self.time += duration
        return (self.h, self.polarization + MU0 * self.h, self.time)

    def _relax(self, dt):
        eq = float(self.weights @ self.states)
        self.polarization = eq if not self.tau else eq + (self.polarization - eq) * math.exp(-dt / self.tau)

    def truth(self):
        return dict(up_fields=self.up.tolist(), down_fields=self.down.tolist(), component_t=float(self.weights[0]), tau_s=self.tau, response_family='relaxing' if self.tau else 'rate_independent')
