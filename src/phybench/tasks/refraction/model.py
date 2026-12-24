"""Deterministic hidden optics model shared by every refraction track."""
from __future__ import annotations
import math
from dataclasses import asdict, dataclass
import numpy as np
AIR_REFRACTIVE_INDEX = 1.0
WAVELENGTHS_NM = (450, 532, 650)
INCIDENT_SIDES = ('air_to_medium', 'medium_to_air')
ANGLE_MIN_DEG = 5.0
ANGLE_MAX_DEG = 75.0
RED_INDEX_RANGE = (1.58, 1.9)
ABBE_NUMBER_RANGE = (18.0, 35.0)
FRAUNHOFER_D_UM = 0.5876
FRAUNHOFER_F_UM = 0.4861
FRAUNHOFER_C_UM = 0.6563

@dataclass(frozen=True)
class RaySolution:
    wavelength_nm: int
    incident_side: str
    incident_angle_deg: float
    reflected_angle_deg: float
    refracted_angle_deg: float | None
    total_internal_reflection: bool
    medium_refractive_index: float
    incident_segment: tuple[tuple[float, float], tuple[float, float]]
    reflected_segment: tuple[tuple[float, float], tuple[float, float]]
    transmitted_segment: tuple[tuple[float, float], tuple[float, float]] | None

    def to_dict(self) -> dict:
        return asdict(self)

class RefractionModel:
    """One seeded transparent-medium episode with optional optical dispersion."""

    def __init__(self, *, seed: int, difficulty: str):
        self.seed = int(seed)
        self.difficulty = str(difficulty).upper()
        if self.difficulty not in {'L1', 'L2', 'L3', 'L4'}:
            raise ValueError(f'unknown refraction difficulty: {difficulty}')
        rng = np.random.default_rng(self.seed + 22171)
        red_index = float(rng.uniform(*RED_INDEX_RANGE))
        if self.difficulty in ('L3', 'L4'):
            abbe_number = float(np.random.default_rng(self.seed + 322171).uniform(*ABBE_NUMBER_RANGE))
            inverse_fc = 1.0 / FRAUNHOFER_F_UM ** 2 - 1.0 / FRAUNHOFER_C_UM ** 2
            inverse_dr = 1.0 / FRAUNHOFER_D_UM ** 2 - 1.0 / 0.65 ** 2
            self.cauchy_b_um2 = (red_index - 1.0) / (abbe_number * inverse_fc - inverse_dr)
            self.cauchy_a = red_index - self.cauchy_b_um2 / 0.65 ** 2
        else:
            self.cauchy_a = red_index
            self.cauchy_b_um2 = 0.0

    def refractive_index(self, wavelength_nm: int) -> float:
        wavelength_nm = int(wavelength_nm)
        if wavelength_nm not in WAVELENGTHS_NM:
            raise ValueError(f'unsupported wavelength: {wavelength_nm} nm')
        wavelength_um = wavelength_nm / 1000.0
        return float(self.cauchy_a + self.cauchy_b_um2 / wavelength_um ** 2)

    @staticmethod
    def _segment(angle_deg: float, *, x_side: float, y_side: float, length: float=1.0):
        angle = math.radians(float(angle_deg))
        point = (x_side * length * math.sin(angle), y_side * length * math.cos(angle))
        return point

    def solve(self, *, incident_angle_deg: float, wavelength_nm: int, incident_side: str, displayed_refracted_angle_deg: float | None=None) -> RaySolution:
        angle = float(incident_angle_deg)
        wavelength = int(wavelength_nm)
        side = str(incident_side)
        if not ANGLE_MIN_DEG <= angle <= ANGLE_MAX_DEG:
            raise ValueError(f'incident angle must be {ANGLE_MIN_DEG:g}-{ANGLE_MAX_DEG:g} degrees')
        if side not in INCIDENT_SIDES:
            raise ValueError(f'unsupported incident side: {side}')
        medium_n = self.refractive_index(wavelength)
        n1, n2 = (AIR_REFRACTIVE_INDEX, medium_n) if side == 'air_to_medium' else (medium_n, AIR_REFRACTIVE_INDEX)
        sine_refracted = n1 / n2 * math.sin(math.radians(angle))
        tir = abs(sine_refracted) > 1.0
        true_refracted = None if tir else math.degrees(math.asin(sine_refracted))
        rendered_refracted = true_refracted if displayed_refracted_angle_deg is None else float(displayed_refracted_angle_deg)
        incident_y = -1.0 if side == 'air_to_medium' else 1.0
        outgoing_y = -incident_y
        incident_start = self._segment(angle, x_side=-1.0, y_side=incident_y)
        reflected_end = self._segment(angle, x_side=1.0, y_side=incident_y)
        transmitted = None
        if not tir and rendered_refracted is not None:
            transmitted_end = self._segment(rendered_refracted, x_side=1.0, y_side=outgoing_y)
            transmitted = ((0.0, 0.0), transmitted_end)
        return RaySolution(wavelength_nm=wavelength, incident_side=side, incident_angle_deg=angle, reflected_angle_deg=angle, refracted_angle_deg=true_refracted, total_internal_reflection=tir, medium_refractive_index=medium_n, incident_segment=(incident_start, (0.0, 0.0)), reflected_segment=((0.0, 0.0), reflected_end), transmitted_segment=transmitted)

    def truth(self) -> dict:
        indices = {str(wavelength): self.refractive_index(wavelength) for wavelength in WAVELENGTHS_NM}
        return {'model_family': 'cauchy_dispersion' if self.difficulty in ('L3', 'L4') else 'constant_index', 'snell_law_supported': True, 'refractive_indices': indices, 'cauchy_a': self.cauchy_a, 'cauchy_b_um2': self.cauchy_b_um2}
