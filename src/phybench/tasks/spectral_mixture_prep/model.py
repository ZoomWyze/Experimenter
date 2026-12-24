"""Ideal nonreacting teaching absorbers, not measured spectra of a named dye.

Concentrations: mmol/L. Concentration times mL is amount in umol.
"""
from __future__ import annotations
import numpy as np

LEVELS = ('L1', 'L2', 'L3', 'L4')
WAVELENGTHS = (450, 550, 650)
STANDARD_MM = .5
BATCH_ML = 100.
RESPONSE = np.array([[.85, .15], [.45, .60], [.12, .95]])


def targets(seed):
    return np.round(np.random.default_rng(int(seed)+61131).uniform(.25,.60,2),3)


class SpectralModel:
    def __init__(self, seed, difficulty):
        if difficulty not in LEVELS:
            raise ValueError('unsupported experiment configuration')
        baseline = np.random.default_rng(int(seed)+81901)
        structure = np.random.default_rng(int(seed)+381901)
        self.rng = np.random.default_rng(int(seed)+581903)
        self.response = RESPONSE*baseline.uniform(.94,1.06,(3,1))
        self.blank = baseline.uniform(.005,.025,3)
        self.stocks = np.diag(baseline.uniform(2.,3.,2))
        self.family = 'pure_stocks'
        self.detector_curvature = 0.
        if difficulty in ('L3', 'L4'):
            # Both stock solutions are contaminated, so neither can serve as
            # an assumed-pure source during recipe calculation.
            self.stocks[1,0] = self.stocks[0,0]*structure.uniform(.18,.30)
            self.stocks[0,1] = self.stocks[1,1]*structure.uniform(.18,.30)
            self.family = 'cross_contaminated'
            self.detector_curvature = float(structure.uniform(.8,1.2))
        self.dispenser_gain = float(baseline.uniform(.997,1.003))
        self.anomaly_id = None
        self._display_cache = {}
        disturbance = np.random.default_rng(int(seed)+781907)
        self._fault_source = disturbance.choice(('stock_a', 'stock_b')) if difficulty in ('L2', 'L4') else None
        self._fault_wavelength = int(disturbance.choice(WAVELENGTHS))
        self._fault_position = int(disturbance.integers(1, 3))
        self._fault_count = 0
        self.last_suspect = False

    def dispense(self, requested):
        return round(float(requested)*self.dispenser_gain,2)

    def absorbance(self, concentration, wavelength, *, suspect=False):
        i = WAVELENGTHS.index(wavelength)
        signal=float(self.response[i]@concentration)
        value = float(self.blank[i]+signal+self.detector_curvature*signal**2)
        value += .18 if suspect else 0.
        return round(value,3)


    def display(self, concentration, wavelength, *, sample_id, source):
        """One immutable display event per specimen/wavelength; fresh aliquots recover."""
        key = (sample_id, wavelength)
        if key not in self._display_cache:
            eligible = source == self._fault_source and wavelength == self._fault_wavelength
            if eligible:
                self._fault_count += 1
            bad = eligible and self._fault_count == self._fault_position
            self._display_cache[key] = (self.absorbance(concentration, wavelength, suspect=bad), bad)
        value, self.last_suspect = self._display_cache[key]
        return value
