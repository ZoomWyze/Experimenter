"""Analytical Michelson gas-cell model shared by both tracks."""
from __future__ import annotations
import numpy as np
LEVELS = ('L1', 'L2', 'L3', 'L4')
WAVELENGTH_NM, CELL_LENGTH_M = (632.8, 0.02)

def normalize_difficulty(value):
    level = str(value or 'L1').upper()
    if level not in LEVELS:
        raise ValueError('difficulty must be L1, L2, L3, or L4')
    return level

class MichelsonRefractivityIdentificationModel:

    def __init__(self, *, seed, difficulty=None):
        self.seed, self.difficulty = (int(seed), normalize_difficulty(difficulty))
        public = np.random.default_rng(np.random.SeedSequence([self.seed, 1101]))
        hidden = np.random.default_rng(np.random.SeedSequence([self.seed, 2200 + (2 if self.difficulty in ('L3', 'L4') else 0)]))
        self.temperature_c = float(public.uniform(19.0, 25.0))
        self.pressures = tuple((float(x) for x in np.linspace(80, 120, 5)))
        self.coefficient = float(hidden.uniform(0.00025, 0.00033)) if self.difficulty not in ('L3', 'L4') else float(hidden.uniform(0.00045, 0.0006))
        self.window_term = 0.0
        self.variant = 'baseline'
        if self.difficulty in ('L3', 'L4'):
            variant_rng = np.random.default_rng(np.random.SeedSequence([self.seed, 4407]))
            shifted = bool(variant_rng.integers(0, 2))
            sign = int(variant_rng.choice([-1, 1]))
            if not shifted:
                self.coefficient = float(hidden.uniform(0.00025, 0.00033))
            self.window_term = float(sign * variant_rng.uniform(1.8, 2.6))
            self.variant = ('shifted' if shifted else 'nominal') + ('_positive' if sign > 0 else '_negative')
        obstacle = np.random.default_rng(np.random.SeedSequence([self.seed, 5501]))
        self.count_offset = float(obstacle.choice([-1, 1]) * obstacle.uniform(0.7, 1.2)) if self.difficulty in ('L2', 'L4') else 0.0
        self.anomaly_sample = int(obstacle.integers(1, 3))

    def fringe_count(self, pressure_kpa, temperature_c=None):
        temperature_k = 273.15 + (self.temperature_c if temperature_c is None else float(temperature_c))
        ideal = 2 * CELL_LENGTH_M * self.coefficient * (float(pressure_kpa) / 100.0) * (293.15 / temperature_k) / (WAVELENGTH_NM * 1e-09)
        return ideal + self.window_term * (float(pressure_kpa) / 100.0) ** 2

    def display(self, pressure_kpa, direction='up', *, anomaly=False, sample_index=0):
        rng = np.random.default_rng(np.random.SeedSequence([self.seed, int(round(float(pressure_kpa) * 10)), 3300 if direction == 'up' else 3301, int(sample_index)]))
        temperature = round(self.temperature_c + float(0.0), 1)
        count = self.fringe_count(pressure_kpa, temperature) + float(0.0)
        if anomaly:
            count += self.count_offset
        return {'pressure_kpa': round(float(pressure_kpa), 1), 'temperature_c': temperature, 'fringe_count': round(count, 2), 'direction': direction, 'anomaly': bool(anomaly)}

    def truth(self):
        return {'coefficient': self.coefficient, 'temperature_c': self.temperature_c, 'classification': 'outside_nominal' if self.coefficient > 0.0004 else 'within_nominal', 'window_term': self.window_term, 'model_class': 'pressure_curvature' if self.window_term else 'linear', 'variant': self.variant}
