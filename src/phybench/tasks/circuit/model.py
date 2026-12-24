"""Hidden circuit for measuring a cell's EMF and internal resistance with analog meters.

Circuit: cell (EMF ``E``, internal resistance ``r``) -> knife switch -> ammeter
(``R_A``) -> rheostat ``R`` -> back to the cell; the voltmeter sits across the
cell terminals. With the switch closed ``E = (R + r + R_A) I + k I²`` and the
voltmeter shows ``V = E - r I - k I²``; with the switch open it shows ``E``.
The polarization coefficient k is zero for an ordinary cell.
"""
from __future__ import annotations
import numpy as np
from phybench.core.sparse_observation import sparse_fault
AMMETER_RESISTANCE_OHM = 0.1
RHEOSTAT_RANGE_OHM = (2.0, 20.0)
VOLTMETER_FULL_SCALE_V = 3.0
AMMETER_FULL_SCALE_A = 0.6
VOLTAGE_NOISE_V = 0.003
CURRENT_NOISE_A = 0.0008
CIRCUIT_DIFFICULTIES = ('L1', 'L2', 'L3', 'L4')

def normalize_difficulty(value: str | None) -> str:
    level = str(value or 'L1').strip().upper()
    if level not in CIRCUIT_DIFFICULTIES:
        raise ValueError(f"circuit difficulty must be one of {', '.join(CIRCUIT_DIFFICULTIES)}")
    return level

class CircuitModel:
    """Ordinary cell, one isolated meter error, or nonlinear polarization."""

    def __init__(self, *, seed: int, difficulty: str | None=None):
        self.seed = int(seed)
        self.difficulty = normalize_difficulty(difficulty)
        rng = np.random.default_rng(self.seed + 91807)
        self.emf_v = float(rng.uniform(1.3, 1.62))
        self.internal_resistance_ohm = float(rng.uniform(0.6, 3.0))
        self.polarization_ohm_per_a = float(rng.uniform(4.0, 8.0)) if self.difficulty in ('L3', 'L4') else 0.0
        display_rng = np.random.default_rng(self.seed + 719903)
        self._loaded_indices: set[int] = set()
        self._anomaly_index = -1
        self._anomaly_indices: set[int] = set()
        self._anomaly_v = float(display_rng.choice([-1, 1]) * display_rng.uniform(0.15, 0.22))

    def true_readings(self, rheostat_ohm: float | None) -> tuple[float, float]:
        """(voltage, current) for a closed switch at ``rheostat_ohm``, or the open-circuit pair for ``None``."""
        if rheostat_ohm is None:
            return (self.emf_v, 0.0)
        resistance = float(rheostat_ohm) + self.internal_resistance_ohm + AMMETER_RESISTANCE_OHM
        k = self.polarization_ohm_per_a
        current = 2 * self.emf_v / (resistance + np.sqrt(resistance ** 2 + 4 * k * self.emf_v))
        return (self.emf_v - current * self.internal_resistance_ohm - k * current ** 2, current)

    def displayed(self, rheostat_ohm: float | None, *, index: int, independent: bool=True) -> tuple[float, float]:
        """What the needles point at: the true values plus small instrument noise."""
        voltage, current = self.true_readings(rheostat_ohm)
        if rheostat_ohm is not None and independent and (index not in self._loaded_indices):
            self._loaded_indices.add(index)
            ordinal = len(self._loaded_indices)
            if self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, 'circuit', ordinal - 1):
                self._anomaly_indices.add(index)
                if self._anomaly_index < 0:
                    self._anomaly_index = index
        if index in self._anomaly_indices:
            voltage += self._anomaly_v
        rng = np.random.default_rng(self.seed * 6151 + index * 37 + 11)
        voltage = float(np.clip(voltage + 0.0, 0.0, VOLTMETER_FULL_SCALE_V))
        current = 0.0 if rheostat_ohm is None else float(np.clip(current + 0.0, 0.0, AMMETER_FULL_SCALE_A))
        return (round(round(voltage / 0.01) * 0.01, 2), round(round(current / 0.002) * 0.002, 3))

    def truth(self) -> dict:
        return {'emf_v': self.emf_v, 'internal_resistance_ohm': self.internal_resistance_ohm, 'polarization_ohm_per_a': self.polarization_ohm_per_a, 'ammeter_resistance_ohm': AMMETER_RESISTANCE_OHM, 'rheostat_range_ohm': list(RHEOSTAT_RANGE_OHM)}
__all__ = ['AMMETER_FULL_SCALE_A', 'AMMETER_RESISTANCE_OHM', 'CIRCUIT_DIFFICULTIES', 'CircuitModel', 'RHEOSTAT_RANGE_OHM', 'VOLTMETER_FULL_SCALE_V', 'normalize_difficulty']
