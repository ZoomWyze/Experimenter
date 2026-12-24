"""Conserved single-stage still with a symmetric Margules teaching liquid."""
from __future__ import annotations
import math
import numpy as np
from pathlib import Path
import json

LEVELS = ("L1", "L2", "L3", "L4")
MOLAR_VOLUME = 100.0
MOLAR_MASS = 85.0
LATENT_HEAT = 40000.0
ALPHA = math.exp(4000.0 * (1 / 350.0 - 1 / 365.0))


def activity_coefficients(x_a, interaction):
    x = float(x_a)
    if not math.isfinite(x) or not 0 <= x <= 1:
        raise ValueError("liquid composition must be between zero and one")
    return math.exp(interaction * (1 - x) ** 2), math.exp(interaction * x ** 2)


def vapor_a(x_a, alpha, interaction):
    ga, gb = activity_coefficients(x_a, interaction)
    return x_a * alpha * ga / ((1 - x_a) * gb + x_a * alpha * ga)


def bubble_temperature(x, interaction):
    """Kelvin at 101.325 kPa; Psat/P = exp(4000(1/Tb - 1/T))."""
    ga, gb = activity_coefficients(x, interaction)
    factor = x * ga * math.exp(4000 / 350) + (1 - x) * gb * math.exp(4000 / 365)
    return 4000 / math.log(factor)


def advance_still(n, a, amount, interaction, *, alpha=ALPHA, max_step=0.0005):
    """RK4 in distillate moles; receiver receives the exact component loss."""
    if not all(math.isfinite(v) for v in (n, a, amount, interaction, alpha, max_step)):
        raise ValueError("finite integration arguments required")
    if n <= 0 or not 0 <= a <= n or not 0 <= amount < n or max_step <= 0 or alpha <= 0:
        raise ValueError("invalid still inventory or withdrawal")
    start_a = a
    steps = max(1, math.ceil(amount / max_step))
    h = amount / steps
    def rate(component, total):
        return -vapor_a(component / total, alpha, interaction)
    for _ in range(steps):
        k1 = rate(a, n)
        k2 = rate(a + h * k1 / 2, n - h / 2)
        k3 = rate(a + h * k2 / 2, n - h / 2)
        k4 = rate(a + h * k3, n - h)
        a += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        n -= h
    removed = start_a - a
    if not -1e-10 <= removed <= amount + 1e-10 or not -1e-10 <= a <= n + 1e-10:
        raise ArithmeticError("component conservation failed")
    return n, a, removed


def rayleigh_distillate_fraction(x0, remaining_fraction, alpha, interaction, steps=1000):
    if not 0 < remaining_fraction <= 1 or steps < 1:
        raise ValueError("invalid remaining fraction or integration steps")
    amount = 1 - remaining_fraction
    _, _, da = advance_still(1.0, x0, amount, interaction, alpha=alpha,
                              max_step=max(amount / steps, 1e-8))
    return da, amount - da


class BatchDistillationPrepModel:
    def __init__(self, *, seed, difficulty=None):
        self.seed = int(seed)
        self.difficulty = str(difficulty or "L1").upper()
        if self.difficulty not in LEVELS:
            raise ValueError("unsupported experiment configuration")
        # The same seed has identical L1/L2 physics and calibration.
        self.config = json.loads((Path(__file__).parent/'configs/result_only_v4_1.json').read_text(encoding='utf8'))
        if self.config['version'] != '4.1' or tuple(self.config['levels']) != LEVELS:
            raise ValueError('invalid experiment configuration')
        streams, params = self.config['rng_streams'], self.config['sampling']
        rng = np.random.default_rng([self.seed, streams['parameters']])
        self.initial_x = float(rng.uniform(*params['initial_x_range']))
        self.refractive_slope = float(rng.uniform(*params['refractive_slope_range']))
        self.refractive_intercept = float(rng.uniform(*params['refractive_intercept_range']))
        structure = np.random.default_rng([self.seed, streams['structure']])
        self.interaction = float(structure.uniform(*self.config['levels'][self.difficulty]['interaction_range']))
        self.alpha = ALPHA
        self.initial_moles = 1.0
        self.family = "nonideal_liquid" if self.interaction else "ideal_liquid"
        self.anomaly_id = None
        disturbance = np.random.default_rng([self.seed, streams['disturbance']])
        self.fault_fraction = int(disturbance.choice(self.config['anomaly']['eligible_fraction_ids']))
        self.fault_position = int(disturbance.choice(self.config['anomaly']['eligible_fresh_sample_positions']))
        self.fault_delta = float(disturbance.choice((-.004,.004)))
        self.fault_enabled = self.config['levels'][self.difficulty]['sparse_error']
        self._fraction_samples_seen = 0
        self._ri_cache = {}
        self.boiling_temperature = bubble_temperature(self.initial_x, self.interaction) - 273.15
        self.public = {
            "initial_volume_ml": 100., "initial_feed_composition_range": [.40, .44],
            "target_component_a_fraction": float(np.random.default_rng([self.seed, 70193]).uniform(.46,.50)), "composition_tolerance": .012,
            "minimum_product_volume_ml": 20., "minimum_a_recovery": .25,
            "molar_volume_ml_per_mol": MOLAR_VOLUME, "molar_mass_g_per_mol": MOLAR_MASS,
            "latent_heat_j_per_mol": LATENT_HEAT, "effective_heater_fraction": .60,
            "warmup_energy_j": 9000., "pressure_kpa": 101.325,
            "pure_boiling_temperatures_k": [350., 365.], "vapor_pressure_exponent_k": 4000.,
            "safe_residual_volume_ml": 15., "temperature_resolution_c": .1,
            "refractive_index_resolution": .0001, "volume_resolution_ml": .1,
            "sample_volume_ml": .2,
            "assumption": "Teaching A/B with equal molar volume: well-mixed single equilibrium stage, ideal vapor, full condensation, no holdup. Liquid ideality is not certified. Sampling consumes inventory."}

    def refractive_display(self, sample):
        key = sample['id']
        if key not in self._ri_cache:
            eligible = sample['source'] == 'fraction' and sample['parent'] == self.fault_fraction
            if eligible:
                self._fraction_samples_seen += 1
            bad = self.fault_enabled and eligible and self._fraction_samples_seen == self.fault_position
            value = self.refractive_index(sample['x']) + (self.fault_delta if bad else 0.)
            self._ri_cache[key] = (round(float(value),4),bad)
        return self._ri_cache[key]

    def vapor_composition(self, x):
        return vapor_a(x, self.alpha, self.interaction)

    def cumulative(self, remaining_fraction):
        return rayleigh_distillate_fraction(self.initial_x, remaining_fraction, self.alpha, self.interaction)

    def refractive_index(self, x):
        return self.refractive_intercept + self.refractive_slope * float(x)

    def truth(self):
        return {"family": self.family, "relative_volatility": self.alpha,
                "interaction": self.interaction, "initial_x": self.initial_x,
                "target_x": self.public["target_component_a_fraction"],
                "boiling_temperature_c": self.boiling_temperature, "anomaly_id": self.anomaly_id}
