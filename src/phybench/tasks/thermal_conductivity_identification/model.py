"""Fourier conduction with constant, piecewise or temperature-dependent kappa."""
from phybench.core.sparse_observation import event_index
import math
import numpy as np
ROD_LENGTH_MM = 200.0
ROD_DIAMETER_MM = 20.0
ROD_AREA_M2 = math.pi * 0.01 ** 2
THERMOCOUPLE_POSITIONS_MM = (0.0, 50.0, 100.0, 150.0, 200.0)
AMBIENT_TEMPERATURE_C = 20.0
POWER_RANGE_W = (5.0, 15.0)
POWER_RESOLUTION_W = 0.1

def profile(power, model_class, kappa=None, kappa_1=None, kappa_2=None, alpha=0.0):
    values = []
    for x in THERMOCOUPLE_POSITIONS_MM:
        distance = (200.0 - x) * 0.001
        if model_class == 'composite':
            theta = power / ROD_AREA_M2 * (min(distance, 0.1) / kappa_2 + max(0.0, distance - 0.1) / kappa_1)
        else:
            potential = power * distance / (ROD_AREA_M2 * kappa)
            theta = 2 * potential / (1 + math.sqrt(1 + 2 * alpha * potential))
        values.append(20.0 + theta)
    return values

class ThermalConductivityModel:

    def __init__(self, *, seed, difficulty=None):
        self.difficulty = str(difficulty or 'L1').upper()
        if self.difficulty not in ('L1', 'L2', 'L3', 'L4'):
            raise ValueError('unsupported experiment configuration')
        rng = np.random.default_rng(np.random.SeedSequence([seed, 42011]))
        self.kappa = float(rng.uniform(100, 250))
        self.alpha = 0.0
        self.kappa_1 = self.kappa_2 = None
        self.model_class = 'uniform'
        if self.difficulty in ('L3', 'L4'):
            variant_rng = np.random.default_rng(np.random.SeedSequence([seed, 42019]))
            if variant_rng.integers(2):
                self.model_class = 'temperature_dependent'
                self.kappa = float(rng.uniform(100, 180))
                self.alpha = float(rng.uniform(0.008, 0.016))
            else:
                self.model_class = 'composite'
                self.kappa_1 = float(rng.uniform(80, 150))
                self.kappa_2 = float(rng.uniform(200, 350))
        # Retained for compatibility; actual fault timing is controlled by sparse_fault in robot_free.py.
        self.anomaly_event = event_index(seed, 'thermal')
        self.anomaly_gain = (0.84, 1.16)[event_index(seed, 'thermal-sign') % 2]
        self.public = {'rod_length_mm': 200.0, 'rod_diameter_mm': 20.0, 'rod_area_m2': ROD_AREA_M2, 'thermocouple_positions_mm': list(THERMOCOUPLE_POSITIONS_MM), 'ambient_temperature_c': 20.0, 'power_range_w': [5.0, 15.0], 'power_resolution_w': 0.1, 'temperature_resolution_C': 0.1, 'temperature_range_C': [0.0, 150.0], 'maximum_tool_requests': 200}

    def temperature_profile(self, power_W):
        return [round(v, 1) for v in profile(power_W, self.model_class, self.kappa, self.kappa_1, self.kappa_2, self.alpha)]

    def truth(self):
        if self.model_class == 'composite':
            return {'model_class': self.model_class, 'kappa_1': self.kappa_1, 'kappa_2': self.kappa_2}
        return {'model_class': self.model_class, 'kappa': self.kappa, 'alpha': self.alpha}
