"""Effective molar enthalpy of a calibrated 1:1 exothermic reaction.

The two stocks contain equal known reactive equivalents. They are deliberately
not labeled HCl/NaOH: a variable effective enthalpy is not the universal dilute
strong-acid neutralization enthalpy. Density, heat capacity and stoichiometry
are calibrated teaching-model assumptions shared by both tracks.
"""
from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault
import math
import numpy as np
ACID_ML = 50.0
BASE_ML = 50.0
CONCENTRATION_M = 1.0
SOLUTION_DENSITY_G_PER_ML = 1.0
SPECIFIC_HEAT_J_PER_G_K = 4.18
MIXING_TIME_CONSTANT_S = 8.0
THERMOMETER_RANGE_C = (10.0, 50.0)
THERMOMETER_NOISE_C = 0.02
CALORIMETRY_DIFFICULTIES = ('L1', 'L2', 'L3', 'L4')
PLACES = ('acid', 'base', 'calorimeter')

def normalize_difficulty(value: str | None) -> str:
    level = str(value or 'L1').strip().upper()
    if level not in CALORIMETRY_DIFFICULTIES:
        raise ValueError(f"calorimetry difficulty must be one of {', '.join(CALORIMETRY_DIFFICULTIES)}")
    return level

class CalorimetryModel:
    """One seeded episode. A finite-loss cup with negligible heat capacity."""

    def __init__(self, *, seed: int, difficulty: str | None=None):
        self.seed = int(seed)
        self.difficulty = normalize_difficulty(difficulty)
        rng = np.random.default_rng(self.seed + 44021)
        self.room_c = float(rng.uniform(16.0, 28.0))
        self.acid_c = self.room_c + float(rng.uniform(-0.8, 0.8))
        self.base_c = self.room_c + float(rng.uniform(-0.8, 0.8))
        # Effective reaction enthalpy is the measured quantity, not a fixed
        # textbook strong-acid value. Keep the full heating trace in range.
        self.delta_h_kj_per_mol = float(rng.uniform(-64.0, -42.0))
        self.calorimeter_heat_capacity_j_per_k = 0.0
        self.heat_loss_per_s = float(rng.uniform(0.0015, 0.0025))
        self.slow_fraction = float(rng.uniform(0.3, 0.45)) if self.difficulty in ('L3', 'L4') else 0.0
        self._anomaly_c = float(np.random.default_rng(self.seed + 910221).uniform(1.1, 1.6))
        self._anomaly_index = None
        self._anomaly_indices = set()
        self._eligible_indices = set()

    @property
    def moles(self) -> float:
        return CONCENTRATION_M * ACID_ML / 1000.0

    @property
    def solution_mass_g(self) -> float:
        return (ACID_ML + BASE_ML) * SOLUTION_DENSITY_G_PER_ML

    @property
    def mixed_initial_c(self) -> float:
        return (self.acid_c * ACID_ML + self.base_c * BASE_ML) / (ACID_ML + BASE_ML)

    @property
    def delta_t_k(self) -> float:
        heat_j = -self.delta_h_kj_per_mol * 1000.0 * self.moles
        return heat_j / (self.solution_mass_g * SPECIFIC_HEAT_J_PER_G_K + self.calorimeter_heat_capacity_j_per_k)

    def mixture_temperature(self, seconds_after_mixing: float) -> float:
        t = max(0.0, float(seconds_after_mixing))
        k = self.heat_loss_per_s
        cooling = math.exp(-k * t)
        rise = self.delta_t_k * (cooling - math.exp(-t / MIXING_TIME_CONSTANT_S)) / (1 - k * MIXING_TIME_CONSTANT_S)
        slow = self.delta_t_k * (cooling - math.exp(-t / 45.0)) / (1 - k * 45.0)
        rise = (1 - self.slow_fraction) * rise + self.slow_fraction * slow
        return self.room_c + (self.mixed_initial_c - self.room_c) * cooling + rise

    def true_temperature(self, place: str, seconds_after_mixing: float | None) -> float:
        if place == 'calorimeter':
            return self.room_c if seconds_after_mixing is None else self.mixture_temperature(seconds_after_mixing)
        return self.acid_c if place == 'acid' else self.base_c

    def displayed(self, true_c: float, *, index: int, time_s: float | None=None) -> float:
        rng = np.random.default_rng(self.seed * 5023 + index * 41 + 9)
        low, high = THERMOMETER_RANGE_C
        if time_s is not None and time_s > 0 and index not in self._eligible_indices:
            self._eligible_indices.add(index)
            if self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, 'calorimetry', len(self._eligible_indices)-1):
                if self._anomaly_index is None:
                    self._anomaly_index = index
                self._anomaly_indices.add(index)
        if index in self._anomaly_indices:
            true_c += self._anomaly_c
        return round(round(float(np.clip(true_c + 0.0, low, high)) / 0.05) * 0.05, 2)

    def truth(self) -> dict:
        return {'delta_h_kj_per_mol': self.delta_h_kj_per_mol, 'delta_t_k': self.delta_t_k, 'acid_initial_c': self.acid_c, 'base_initial_c': self.base_c, 'mixed_initial_c': self.mixed_initial_c, 'max_temperature_c': self.mixed_initial_c + self.delta_t_k, 'moles_water_formed': self.moles, 'solution_mass_g': self.solution_mass_g, 'specific_heat_j_per_g_k': SPECIFIC_HEAT_J_PER_G_K, 'calorimeter_heat_capacity_j_per_k': self.calorimeter_heat_capacity_j_per_k, 'heat_loss_per_s': self.heat_loss_per_s, 'slow_fraction': self.slow_fraction}
__all__ = ['ACID_ML', 'BASE_ML', 'CALORIMETRY_DIFFICULTIES', 'CONCENTRATION_M', 'CalorimetryModel', 'PLACES', 'SPECIFIC_HEAT_J_PER_G_K', 'THERMOMETER_RANGE_C', 'normalize_difficulty']
