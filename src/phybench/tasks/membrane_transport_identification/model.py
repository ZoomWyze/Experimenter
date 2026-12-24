"""Solution diffusion, film polarization and explicitly phenomenological history."""
import math
import numpy as np
PARAMETERS = ('A0', 'B0', 'k0', 'chi', 'tau')
LIMITS = ((1.0, 4.0), (0.1, 0.8), (8.0, 50.0), (0.0, 0.07), (0.0, 1.5))
AREA = 0.01

def steady(parameters, z, pressure, crossflow, feed):
    a, b, k, _, _ = parameters
    a *= math.exp(-z)
    b *= math.exp(-0.5 * z)
    k *= math.sqrt(crossflow / 0.1)
    if feed == 0:
        return (a * pressure, 0.0)
    lo, hi = (0.0, a * pressure)
    for _ in range(38):
        j = (lo + hi) / 2
        ex = math.exp(j / k)
        cp = b * feed * ex / (j + b * ex)
        cm = feed * ex * (j + b) / (j + b * ex)
        if j > a * (pressure - 0.04956 * (cm - cp)):
            hi = j
        else:
            lo = j
    j = (lo + hi) / 2
    ex = math.exp(j / k)
    return (j, b * feed * ex / (j + b * ex))

def advance(parameters, z, *, pressure, crossflow, feed, duration):
    chi, tau = parameters[3:]
    target = chi * max(pressure - 8, 0)
    n = max(8, int(math.ceil(duration / 0.025)))
    dt = duration / n
    water = salt = 0.0
    for _ in range(n):
        mid = target - (target - z) * math.exp(-dt / (2 * tau)) if tau > 0 and target > z else z
        j, cp = steady(parameters, mid, pressure, crossflow, feed)
        dv = j * AREA * 1000 * dt / 60
        water += dv
        salt += dv * cp
        if tau > 0 and target > z:
            z = target - (target - z) * math.exp(-dt / tau)
    return (np.array([water, 0.12 * salt / water]), z)

class Model:

    def __init__(self, seed, difficulty):
        rng = np.random.default_rng([int(seed), 731])
        self.parameters = [rng.uniform(1.8, 2.8), rng.uniform(0.25, 0.45), rng.uniform(16, 30), 0.0, 0.0]
        if difficulty in ('L3', 'L4'):
            self.parameters[3:] = [rng.uniform(0.025, 0.045), rng.uniform(0.35, 0.75)]

    def truth(self):
        return dict(zip(PARAMETERS, self.parameters), mechanism='history_dependent' if self.parameters[3] else 'stationary')
