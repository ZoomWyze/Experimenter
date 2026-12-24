"""Conserving two-component chromatographic impulse-response model."""
from __future__ import annotations
import math
import numpy as np

LEVELS = ("L1", "L2", "L3", "L4")
FEED_MG = 100.0


def normalize_difficulty(value):
    level = str(value or "L1").strip().upper()
    if level not in LEVELS:
        raise ValueError("unsupported experiment configuration")
    return level


def _cdf(z):
    return 0.5 * (1.0 + math.erf(float(z) / math.sqrt(2.0)))


class ColumnChromatographyModel:
    """A calibrated teaching column represented by broadened, conserved elution bands.

    The teaching apparatus calibrates TLC and column retention to the same k.
    Ideal displays have only normal rounding; real displays have one local error.
    """
    def __init__(self, *, seed, difficulty=None):
        self.seed = int(seed)
        self.difficulty = normalize_difficulty(difficulty)
        rng = np.random.default_rng(np.random.SeedSequence([self.seed, 920]))
        self.feed_a_fraction = float(rng.uniform(0.42, 0.58))
        # Vary sample retention enough that a fixed time window is not an
        # effective substitute for observing and selecting actual fractions.
        self.base_a = float(rng.uniform(2.0, 7.0))
        selectivity = float(rng.uniform(1.55, 2.05))
        self.base_b = self.base_a * selectivity
        self.slope_a = float(rng.uniform(1.7, 2.1))
        self.slope_b = float(rng.uniform(2.2, 2.7))
        self.selectivity_center = float(rng.uniform(0.30, 0.75))
        self.tlc_anomaly_id = None
        noise = np.random.default_rng([self.seed, 923])
        self.anomaly_plate = int(noise.integers(0, 9))
        self.anomaly_component = str(noise.choice(['A','B']))
        self.anomaly_delta_mm = float(noise.choice([-1,1]))*float(noise.uniform(8.,12.))
        self.public = {
            "goal": "Prepare an actual mixed product enriched in component A.",
            "feed_a_fraction_range": [.42, .58], "feed_mass_mg": FEED_MG, "target_component": "A", "minimum_product_purity": 0.90,
            "minimum_recovery_fraction": 0.30, "tlc_plate_length_mm": 80,
            "tlc_position_resolution_mm": 1.0, "fraction_step_range_ml": [0.25, 1.0],
            "fraction_step_resolution_ml": 0.05, "fraction_detector_resolution_mg": 0.01, "product_detector_resolution_fraction": 0.001,
            "solvent_strength_range": [0.25, 0.80], "tool_request_budget": 200,
            "model_scope": "Calibrated teaching column: Rf=1/(1+k); band mean=2*(1+k) mL and sigma=max(0.30,0.06*mean) mL. Reference partition law k_i=b_i*exp(-m_i*(strength-0.5)) has unknown shared component parameters; assess its applicability. Mass is conserved. Normal TLC position error <=0.25 mm; occasional local display errors may occur.",
        }
        self.cumulative_ml = 0.0
        self.eluted_a_mg = 0.0
        self.eluted_b_mg = 0.0

    def retention(self, component, strength):
        s = float(strength)
        if self.difficulty in ("L3", "L4") and component == "B":
            # Solvent-dependent relative affinity is persistent, not a display fault.
            # A narrow useful solvent interval prevents one weak eluent solving all samples.
            selectivity = 1.01 + .40 * math.exp(-((s - self.selectivity_center) / .10) ** 2)
            return self.retention("A", s) * selectivity
        base, slope = (self.base_a, self.slope_a) if component == "A" else (self.base_b, self.slope_b)
        return base * math.exp(-slope * (s - 0.5))

    def tlc_rf(self, component, strength, event_index):
        k = self.retention(component, strength)
        return min(0.95, max(0.03, 1.0 / (1.0 + k)))

    def tlc_display(self, strength, event_index):
        rf_a = self.tlc_rf("A", strength, 2 * event_index)
        rf_b = self.tlc_rf("B", strength, 2 * event_index + 1)
        if self.difficulty in ('L2','L4') and event_index == self.anomaly_plate:
            if self.anomaly_component == 'A':
                rf_a=min(.97,max(.01,rf_a+self.anomaly_delta_mm/80))
            else:
                rf_b=min(.97,max(.01,rf_b+self.anomaly_delta_mm/80))
            self.tlc_anomaly_id=str(event_index)
        return rf_a,rf_b

    def interval_release(self, strength, start_ml, end_ml):
        masses = {}
        for component, initial in (("A", FEED_MG * self.feed_a_fraction),
                                   ("B", FEED_MG * (1.0 - self.feed_a_fraction))):
            retention = self.retention(component, strength)
            mean = 2.0 * (1.0 + retention)
            sigma = max(0.30, 0.06 * mean)
            low = _cdf((start_ml - mean) / sigma)
            high = _cdf((end_ml - mean) / sigma)
            released = initial * max(0.0, min(1.0, high - low))
            masses[component] = released
        return masses

    def truth(self):
        is_unknown = self.difficulty in ("L3", "L4")
        return {"model_family": "gaussian_selectivity" if is_unknown else "monotonic_exponential",
                "feed_a_fraction": self.feed_a_fraction,
                "base_a": self.base_a, "base_b": self.base_b, "selectivity": self.base_b / self.base_a,
                "tlc_anomaly_id": self.tlc_anomaly_id,
                "selectivity_center": self.selectivity_center if is_unknown else None}


# Keep the public task module name aligned with robot_free.py and existing imports.
ColumnChromatographyPrepModel = ColumnChromatographyModel
