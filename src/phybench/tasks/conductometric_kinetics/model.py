"""Integrated ester + hydroxide kinetics; mol/L, seconds, mS/cm."""
from __future__ import annotations
import math
import numpy as np
LEVELS = ('L1', 'L2', 'L3', 'L4')
STOCK = 0.05

def conductivity(t, ester_ml, base_ml, temperature_c, alpha, k_ref, activation_energy, offset):
    a = STOCK * ester_ml / (ester_ml + base_ml) * alpha
    b = STOCK * base_ml / (ester_ml + base_ml)
    k = k_ref * math.exp(activation_energy * 1000 / 8.314 * (1 / 298.15 - 1 / (temperature_c + 273.15)))
    d = b - a
    exponent = d * k * t
    remaining = 0.0 if exponent > 700 else a / (1 + b * (k * t if abs(d) < 1e-12 else math.expm1(exponent) / d))
    extent = a - remaining
    return ((50.1 + 198.5) * b - (198.5 - 40.9) * extent) * (1 + 0.02 * (temperature_c - 25)) + offset


def dual_ester_conductivity(t, ester_ml, base_ml, temperature_c, fast_fraction, rho, k_ref, activation_energy, slow_activation_energy, offset):
    """Competitive parallel dual-ester saponification via coupled 3-species RK4 ODE."""
    a0 = STOCK * ester_ml / (ester_ml + base_ml)
    b0 = STOCK * base_ml / (ester_ml + base_ml)
    k1 = k_ref * math.exp(activation_energy * 1000 / 8.314 * (1 / 298.15 - 1 / (temperature_c + 273.15)))
    k2 = rho * k_ref * math.exp(slow_activation_energy * 1000 / 8.314 * (1 / 298.15 - 1 / (temperature_c + 273.15)))
    e1 = fast_fraction * a0
    e2 = (1.0 - fast_fraction) * a0
    b = b0
    if t > 0:
        n_steps = max(60, int(math.ceil(t)))
        dt = t / n_steps
        for _ in range(n_steps):
            k1_e1 = -k1 * e1 * b
            k1_e2 = -k2 * e2 * b
            k1_b = -(k1 * e1 + k2 * e2) * b

            e1_2 = e1 + 0.5 * dt * k1_e1
            e2_2 = e2 + 0.5 * dt * k1_e2
            b_2 = b + 0.5 * dt * k1_b
            k2_e1 = -k1 * e1_2 * b_2
            k2_e2 = -k2 * e2_2 * b_2
            k2_b = -(k1 * e1_2 + k2 * e2_2) * b_2

            e1_3 = e1 + 0.5 * dt * k2_e1
            e2_3 = e2 + 0.5 * dt * k2_e2
            b_3 = b + 0.5 * dt * k2_b
            k3_e1 = -k1 * e1_3 * b_3
            k3_e2 = -k2 * e2_3 * b_3
            k3_b = -(k1 * e1_3 + k2 * e2_3) * b_3

            e1_4 = e1 + dt * k3_e1
            e2_4 = e2 + dt * k3_e2
            b_4 = b + dt * k3_b
            k4_e1 = -k1 * e1_4 * b_4
            k4_e2 = -k2 * e2_4 * b_4
            k4_b = -(k1 * e1_4 + k2 * e2_4) * b_4

            e1 += (dt / 6.0) * (k1_e1 + 2.0 * k2_e1 + 2.0 * k3_e1 + k4_e1)
            e2 += (dt / 6.0) * (k1_e2 + 2.0 * k2_e2 + 2.0 * k3_e2 + k4_e2)
            b += (dt / 6.0) * (k1_b + 2.0 * k2_b + 2.0 * k3_b + k4_b)
    extent = b0 - b
    return ((50.1 + 198.5) * b0 - (198.5 - 40.9) * extent) * (1 + 0.02 * (temperature_c - 25)) + offset

class ConductometricKineticsModel:

    def __init__(self, *, seed, difficulty=None):
        self.difficulty = str(difficulty or 'L1').upper()
        if self.difficulty not in LEVELS:
            raise ValueError('unsupported experiment configuration')
        rng = np.random.default_rng([int(seed), 71])
        self.standard_display_offset = 0.25 if self.difficulty in ('L2', 'L4') else 0.0
        self.anomaly_id = None
        self.anomaly_ids = set()
        k_ref = float(rng.uniform(0.08, 0.16))
        activation_energy = float(rng.uniform(35, 55))
        conductivity_offset = float(rng.uniform(-0.04, 0.04))
        if self.difficulty in ('L3', 'L4'):
            fast_ester_fraction = float(rng.uniform(0.45, 0.65))
            slow_rate_ratio = float(rng.uniform(0.08, 0.22))
            slow_activation_energy = activation_energy + float(rng.uniform(15.0, 25.0))
        else:
            fast_ester_fraction = 1.0
            slow_rate_ratio = 1.0
            slow_activation_energy = activation_energy
        self.hidden = dict(
            effective_ester_fraction=1.0,
            fast_ester_fraction=fast_ester_fraction,
            slow_rate_ratio=slow_rate_ratio,
            k_ref=k_ref,
            activation_energy_kj_mol=activation_energy,
            slow_activation_energy_kj_mol=slow_activation_energy,
            conductivity_offset=conductivity_offset,
        )
        from .contract import SETUP
        import copy
        self.public = copy.deepcopy(SETUP)

    def value(self, t, ester, base, temperature):
        h = self.hidden
        if self.difficulty in ('L3', 'L4'):
            return dual_ester_conductivity(
                t,
                ester,
                base,
                temperature,
                h['fast_ester_fraction'],
                h['slow_rate_ratio'],
                h['k_ref'],
                h['activation_energy_kj_mol'],
                h['slow_activation_energy_kj_mol'],
                h['conductivity_offset'],
            )
        return conductivity(t, ester, base, temperature, h['effective_ester_fraction'], h['k_ref'], h['activation_energy_kj_mol'], h['conductivity_offset'])

    def truth(self):
        return dict(self.hidden)
