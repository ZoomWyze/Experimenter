"""Small-deflection beam model with an effective rotational clamp spring."""
from __future__ import annotations
import math
import numpy as np
from phybench.core.sparse_observation import sparse_fault
LEVELS = ('L1', 'L2', 'L3', 'L4')
WIDTH_MM = 20.0
LENGTHS_MM = (100.0, 140.0, 180.0, 220.0)
LOADS_N = (0.5, 1.0, 1.5)
E_RANGE_GPA = (60.0, 90.0)
THICKNESS_RANGE_MM = (1.8, 2.2)

def normalize_difficulty(value):
    level = str(value or 'L1').strip().upper()
    if level not in LEVELS:
        raise ValueError('difficulty must be L1, L2, L3, or L4')
    return level

def deflection_mm(load_n, length_mm, width_mm, thickness_mm, modulus_gpa, clamp_nm_per_rad):
    """Euler-Bernoulli tip compliance plus the rigid-body clamp rotation term."""
    values = (load_n, length_mm, width_mm, thickness_mm, modulus_gpa, clamp_nm_per_rad)
    if not all((math.isfinite(float(value)) and float(value) > 0 for value in values)):
        raise ValueError('beam parameters must be finite and positive')
    p, length = (load_n, length_mm / 1000.0)
    width, thickness = (width_mm / 1000.0, thickness_mm / 1000.0)
    inertia = width * thickness ** 3 / 12.0
    modulus = modulus_gpa * 1000000000.0
    elastic = p * length ** 3 / (3.0 * modulus * inertia)
    clamp = p * length ** 2 / clamp_nm_per_rad
    return 1000.0 * (elastic + clamp)

class CantileverElasticityIdentificationModel:

    def __init__(self, *, seed, difficulty=None):
        self.seed = int(seed)
        self.difficulty = normalize_difficulty(difficulty)
        physical_level = 1 if self.difficulty in ('L3', 'L4') else 0
        rng = np.random.default_rng(np.random.SeedSequence([self.seed, 910, physical_level]))
        self.modulus_gpa = float(rng.uniform(*E_RANGE_GPA))
        self.thickness_mm = float(rng.uniform(*THICKNESS_RANGE_MM))
        self.clamp_nm_per_rad = 1e+30
        if self.difficulty in ('L3', 'L4'):
            self.clamp_nm_per_rad = float(rng.uniform(70.0, 130.0))
        self.anomaly_id = None
        self.anomalies = []
        self.public = {'goal': 'Identify the beam elastic response and the observable clamp compliance domain.', 'beam_width_nominal_mm': WIDTH_MM, 'free_lengths_mm': list(LENGTHS_MM), 'available_loads_n': list(LOADS_N), 'length_resolution_mm': 1.0, 'width_resolution_mm': 0.01, 'thickness_resolution_mm': 0.01, 'load_resolution_n': 0.01, 'dial_resolution_mm': 0.01, 'model_scope': 'Rectangular, uniform, linearly elastic beam; small deflection; incremental tip displacement after subtracting the unloaded dial zero. Effective rotational clamp stiffness is in N m/rad.', 'reading_budget': 200, 'displacement_range_mm': [0.0, 12.0], 'baseline_support': 'Rigid support is the usual beam reference.'}

    def display(self, load_n, length_mm, reading_index, acquisition_index=None):
        rng = np.random.default_rng(np.random.SeedSequence([self.seed, reading_index, 911]))
        value = deflection_mm(load_n, length_mm, WIDTH_MM, self.thickness_mm, self.modulus_gpa, self.clamp_nm_per_rad)
        value += float(0.0)
        idx = int(reading_index) if acquisition_index is None else int(acquisition_index)
        if self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, 'cantilever_elasticity_identification', idx):
            value += 0.08
            rid = str(reading_index)
            self.anomaly_id = rid
            if rid not in self.anomalies:
                self.anomalies.append(rid)
        return round(max(0.0, value), 2)

    def truth(self):
        return {'young_modulus_gpa': self.modulus_gpa, 'thickness_mm': self.thickness_mm, 'clamp_stiffness_nm_per_rad': self.clamp_nm_per_rad, 'anomaly_id': self.anomaly_id}
