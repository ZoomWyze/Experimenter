"""Seeded far-field double-slit and single-slit-envelope measurements."""
from __future__ import annotations
import math
from typing import Any
import numpy as np
LEVELS = ('L1', 'L2', 'L3', 'L4')
WAVELENGTHS_NM = (500, 600, 650)
SCREEN_DISTANCES_M = (0.9, 1.0, 1.1, 1.2, 1.3)
SCREEN_POSITIONS_MM = tuple((round(x, 2) for x in np.arange(-8.0, 8.001, 0.2)))

def normalize_difficulty(value: str | None) -> str:
    level = str(value or 'L1').strip().upper()
    if level not in LEVELS:
        raise ValueError('difficulty must be L1, L2, L3, or L4')
    return level

class DoubleSlitModel:
    """Far-field approximation; slit ratio is an integer so missing orders are testable."""

    def __init__(self, *, seed: int, difficulty: str | None=None):
        self.seed = int(seed)
        self.difficulty = normalize_difficulty(difficulty)
        level_index = 0 if self.difficulty not in ('L3', 'L4') else 2
        self._public_rng = np.random.default_rng(np.random.SeedSequence([self.seed, 42001]))
        self._hidden_rng = np.random.default_rng(np.random.SeedSequence([self.seed, 42002, level_index]))
        self._noise_rng = np.random.default_rng(np.random.SeedSequence([self.seed, 42003, level_index]))
        self.slit_width_mm = float(self._hidden_rng.uniform(0.105, 0.145))
        ratio_range = (4, 6)
        self.separation_ratio = int(self._hidden_rng.integers(ratio_range[0], ratio_range[1] + 1))
        self.slit_separation_mm = self.slit_width_mm * self.separation_ratio
        self.phase_offset_rad = float(self._hidden_rng.uniform(0.6, 1.0)) if self.difficulty in ('L3', 'L4') else 0.0
        self.public: dict[str, Any] = {'goal': 'identify slit separation and width from a two-slit interference pattern and its diffraction envelope', 'wavelengths_nm': list(WAVELENGTHS_NM), 'screen_distance_range_m': [0.9, 1.3], 'screen_distance_step_m': 0.1, 'screen_range_mm': [-8.0, 8.0], 'screen_sample_step_mm': 0.2, 'intensity_resolution': 0.001, 'maximum_tool_requests': 200}

    @staticmethod
    def intensity(y_mm: float, wavelength_nm: int, distance_m: float, slit_separation_mm: float, slit_width_mm: float, phase_offset_rad: float=0.0) -> float:
        wavelength_m = float(wavelength_nm) * 1e-09
        y_m = float(y_mm) * 0.001
        sin_theta = y_m / math.sqrt(float(distance_m) ** 2 + y_m ** 2)
        phase = math.pi * slit_separation_mm * 0.001 * sin_theta / wavelength_m
        envelope_phase = math.pi * slit_width_mm * 0.001 * sin_theta / wavelength_m
        envelope = 1.0 if abs(envelope_phase) < 1e-12 else (math.sin(envelope_phase) / envelope_phase) ** 2
        return float(envelope * math.cos(phase + phase_offset_rad) ** 2)

    def pattern(self, wavelength_nm: int, distance_m: float) -> list[float]:
        values = []
        for y_mm in SCREEN_POSITIONS_MM:
            value = self.intensity(y_mm, wavelength_nm, distance_m, self.slit_separation_mm, self.slit_width_mm, self.phase_offset_rad)
            value += float(0.0)
            values.append(round(min(1.0, max(0.0, value)), 3))
        return values

    def missing_orders(self) -> list[int]:
        if self.phase_offset_rad != 0.0:
            return []
        return [order for order in range(-12, 13) if order and order % self.separation_ratio == 0]

    def truth(self) -> dict[str, Any]:
        return {'slit_separation_mm': self.slit_separation_mm, 'slit_width_mm': self.slit_width_mm, 'separation_to_width_ratio': self.separation_ratio, 'missing_orders': self.missing_orders(), 'phase_offset_rad': self.phase_offset_rad}

def fit_pattern_records(records: list[dict[str, Any]]) -> tuple[float, float]:
    """Fit public detector samples; clipped residuals tolerate one bad display region."""
    if not records:
        raise ValueError('at least one measured pattern is required')

    def loss(d_values, a_values):
        d_grid, a_grid = np.meshgrid(d_values, a_values, indexing='ij')
        d_flat, a_flat = (d_grid.ravel(), a_grid.ravel())
        total = np.zeros_like(d_flat)
        count = 0
        for row in records:
            positions = np.asarray(row['positions_mm'], dtype=float) * 0.001
            sin_theta = positions / np.sqrt(float(row['distance_m']) ** 2 + positions ** 2)
            wavelength = float(row['wavelength_nm']) * 1e-09
            phase = np.pi * (d_flat[:, None] * 0.001) * sin_theta[None, :] / wavelength
            envelope_phase = np.pi * (a_flat[:, None] * 0.001) * sin_theta[None, :] / wavelength
            predicted = np.sinc(envelope_phase / np.pi) ** 2 * np.cos(phase) ** 2
            residual = np.abs(predicted - np.asarray(row['intensities'], dtype=float)[None, :])
            total += np.minimum(residual, 0.025).sum(axis=1)
            count += residual.shape[1]
        return total / max(count, 1)
    coarse_d = np.arange(0.35, 1.321, 0.004)
    coarse_a = np.arange(0.1, 0.1501, 0.002)
    index = int(np.argmin(loss(coarse_d, coarse_a)))
    a_count = len(coarse_a)
    d0, a0 = (coarse_d[index // a_count], coarse_a[index % a_count])
    fine_d = np.arange(max(0.35, d0 - 0.008), min(1.321, d0 + 0.0081), 0.0002)
    fine_a = np.arange(max(0.1, a0 - 0.006), min(0.1501, a0 + 0.0061), 0.0002)
    index = int(np.argmin(loss(fine_d, fine_a)))
    a_count = len(fine_a)
    return (float(fine_d[index // a_count]), float(fine_a[index % a_count]))
