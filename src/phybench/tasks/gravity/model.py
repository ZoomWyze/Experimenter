"""Paired scientific models for the law/observation difficulty matrix."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq

HEIGHT_MIN_M = .55
HEIGHT_MAX_M = 2.25
SAMPLE_HZ = 160.
BASELINE_G_RANGE_M_S2 = (4., 13.5)
LEVELS = ('L1', 'L2', 'L3', 'L4')


def normalize_difficulty(value):
    level = str(value or 'L1').strip().upper()
    if level not in LEVELS:
        raise ValueError('unknown gravity difficulty')
    return level


@dataclass(frozen=True)
class GravityParameters:
    difficulty: str
    base_g_m_s2: float
    slope_m_s3: float = 0.
    curvature_m_s4: float = 0.

    @property
    def model_family(self):
        return 'time_varying' if self.slope_m_s3 else 'constant_normal'


class GravityModel:
    """From-rest motion in a simulated field; time origin resets on release."""
    def __init__(self, *, seed, difficulty=None):
        self.seed = int(seed)
        self.difficulty = normalize_difficulty(difficulty)
        rng = np.random.default_rng(np.random.SeedSequence([self.seed, 73191, 0]))
        base = float(rng.uniform(*BASELINE_G_RANGE_M_S2))
        slope = curvature = 0.
        if self.difficulty in ('L3', 'L4'):
            structure = np.random.default_rng(np.random.SeedSequence([self.seed, 73191, 3]))
            slope = base * float(structure.uniform(2.5, 4.))
            curvature = base * float(structure.uniform(.8, 2.))
        self.parameters = GravityParameters(self.difficulty, base, slope, curvature)
        t = np.linspace(0., .9 * self.longest_fall_s(), 181)
        d = self.displacement(t)
        basis = .5*t*t
        fitted_g = float(basis@d/(basis@basis))
        self.structural_gap_rms_m = float(np.sqrt(np.mean((d-fitted_g*basis)**2)))

    def acceleration(self, time_s):
        t = np.asarray(time_s, dtype=float)
        p = self.parameters
        result = p.base_g_m_s2 + p.slope_m_s3*t + p.curvature_m_s4*t*t
        return float(result) if result.ndim == 0 else result

    def displacement(self, time_s):
        t = np.asarray(time_s, dtype=float)
        p = self.parameters
        return .5*p.base_g_m_s2*t*t + p.slope_m_s3*t**3/6 + p.curvature_m_s4*t**4/12

    def flight_time(self, height):
        return float(brentq(lambda t: float(self.displacement(t))-height, 0., 4.))

    def longest_fall_s(self):
        return self.flight_time(HEIGHT_MAX_M)

    def simulate_drop(self, height_m, *, sample_hz=SAMPLE_HZ, measurement_noise_m=0.):
        height = float(height_m)
        if not HEIGHT_MIN_M <= height <= HEIGHT_MAX_M:
            raise ValueError('height must be between 0.55 and 2.25 m')
        if measurement_noise_m:
            raise ValueError('observation errors belong to display events, not the scientific model')
        duration = self.flight_time(height)
        t = np.append(np.arange(0., duration, 1./float(sample_hz)), duration)
        y = np.maximum(0., height-self.displacement(t))
        y[-1] = 0.
        return dict(t_s=t.tolist(), height_m=y.tolist(), initial_height_m=height,
                    duration_s=duration, sample_hz=float(sample_hz))

    def truth(self):
        p = self.parameters
        horizon = .9*self.longest_fall_s()
        grid = np.linspace(0., horizon, 181)
        return dict(model_family=p.model_family,
                    law_axis='unknown' if p.slope_m_s3 else 'known',
                    gravity_constant=p.slope_m_s3 == 0., g_reference_m_s2=p.base_g_m_s2,
                    acceleration_coefficients=[p.base_g_m_s2,p.slope_m_s3,p.curvature_m_s4],
                    g_min_m_s2=float(np.min(self.acceleration(grid))),
                    g_max_m_s2=float(np.max(self.acceleration(grid))),
                    verification_horizon_s=horizon, structural_gap_rms_m=self.structural_gap_rms_m)
