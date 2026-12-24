"""Monotone photoemission curve; space-charge law is a teaching approximation."""
import math
import numpy as np
FREQUENCIES_HZ = (500000000000000.0, 575000000000000.0, 650000000000000.0, 725000000000000.0, 800000000000000.0)
VOLTAGE_RANGE_V = (0.0, 3.6)
VOLTAGE_RESOLUTION_V = 0.01
FREQUENCY_RESOLUTION_HZ = 1000000000000.0

class PhotoelectricEffectModel:

    def __init__(self, *, seed, difficulty=None):
        self.difficulty = str(difficulty or 'L1').upper()
        if self.difficulty not in ('L1', 'L2', 'L3', 'L4'):
            raise ValueError('unsupported experiment configuration')
        rng = np.random.default_rng(np.random.SeedSequence([seed, 42012]))
        self.h_over_e = float(rng.uniform(3.8e-15, 4.5e-15))
        self.phi_eV = float(rng.uniform(1.1, 1.4))
        self.width = float(rng.uniform(0.08, 0.14))
        self.exponent = float(rng.uniform(0.8, 1.6))
        self.space_charge = float(rng.uniform(0.18, 0.32)) if self.difficulty in ('L3', 'L4') else 0.0
        self.public = {'available_frequencies_Hz': list(FREQUENCIES_HZ), 'voltage_range_V': list(VOLTAGE_RANGE_V), 'intensity_range': [0.25, 1.0], 'maximum_tool_requests': 200, 'nominal_work_function_eV': [1.1, 1.4]}

    def stopping_potential(self, frequency_Hz, intensity=1.0):
        return self.h_over_e * frequency_Hz - self.phi_eV - self.space_charge * math.sqrt(intensity)

    def photocurrent(self, frequency_Hz, voltage_V, intensity=1.0):
        fraction = min(1.0, max(0.0, (self.stopping_potential(frequency_Hz, intensity) - voltage_V) / self.width))
        return round(intensity * fraction ** self.exponent, 3)

    def truth(self):
        return {'model_class': 'space_charge' if self.space_charge else 'nominal', 'h_over_e': self.h_over_e, 'phi_eV': self.phi_eV, 'space_charge': self.space_charge}
