"""Independent science/observation streams; current-dependent shunt response."""
from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault
import json
from pathlib import Path
import numpy as np
RANGES = {'low': .1, 'high': .3}
IG_A, RG_OHM, REFERENCE_OHM = .001, 100., 10.
FAULTS = ('none', 'zero_offset', 'low_shunt', 'high_shunt', 'nonlinear_low', 'nonlinear_high')
def nominal_shunt(name):
    return IG_A * RG_OHM / (RANGES[name] - IG_A)
def infer_shunt(name, gain):
    return gain * IG_A * RG_OHM / (RANGES[name] - gain * IG_A)
class AmmeterModel:
    def __init__(self, seed, difficulty):
        config = json.loads((Path(__file__).parent/'configs/result_only_v3.json').read_text())
        self.config = config
        if difficulty not in config['levels']:
            raise ValueError('unsupported experiment configuration')
        self.seed, self.difficulty = seed, difficulty
        unknown = difficulty in ('L3', 'L4')
        rng = np.random.default_rng(np.random.SeedSequence([seed, 320, int(unknown)]))
        self.shunts = {k: nominal_shunt(k)*float(rng.uniform(.998, 1.002)) for k in RANGES}
        self.zero = float(rng.uniform(-.08, .08))
        self.source_gain = float(rng.uniform(.97, 1.03))
        self.nonlinear = {k: 0. for k in RANGES}
        self.power = int(rng.choice([2, 3]))
        self.fault = str(rng.choice(FAULTS[:4]))
        if unknown:
            name = str(rng.choice(list(RANGES)))
            self.fault = 'nonlinear_' + name
            self.nonlinear[name] = float(rng.choice([-1, 1])*rng.uniform(*config['curvature_div_range']))
        elif self.fault == 'zero_offset':
            self.zero = float(rng.choice([-1, 1])*rng.uniform(5, 8))
        elif self.fault != 'none':
            self.shunts[self.fault.split('_')[0]] *= 1+float(rng.choice([-1, 1])*rng.uniform(.12, .24))
        self.original_shunts = dict(self.shunts)
        self.original_zero = self.zero
        self.original_nonlinear = dict(self.nonlinear)
        self.anomaly_id = None
        self.anomalies = []
        self.observation_config = config['observation']
    def coefficients(self, name, *, original=False):
        shunt = (self.original_shunts if original else self.shunts)[name]
        zero = self.original_zero if original else self.zero
        curvature = (self.original_nonlinear if original else self.nonlinear)[name]
        result = [zero, 100*shunt/(RG_OHM+shunt)*RANGES[name]/IG_A, 0., 0.]
        result[self.power] += curvature
        return result
    def deflection(self, current, name, *, original=False):
        return float(np.polynomial.polynomial.polyval(current/RANGES[name], self.coefficients(name, original=original)))
    def circuit(self, source_v, range_name):
        from scipy.optimize import brentq
        # The zero-current shunt fixes the linear divider term. The nonlinear
        # assembly modifies movement current and therefore its terminal voltage,
        # rather than injecting a display error into the science state.
        voltage = source_v*self.source_gain
        def balance(current):
            movement_a = IG_A*(self.deflection(current, range_name)-self.zero)/100
            return (REFERENCE_OHM+.1)*current + RG_OHM*movement_a - voltage
        current = brentq(balance, 0., voltage/(REFERENCE_OHM+.1)) if voltage else 0.
        return current, self.deflection(current, range_name)
    def display(self, source_v, range_name, index):
        current, deflection = self.circuit(source_v, range_name)
        rng = np.random.default_rng(np.random.SeedSequence([self.seed, index, 321]))
        if self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, 'ammeter_calibration_fault', index):
            deflection += float(rng.choice([-1, 1])*rng.uniform(*self.observation_config['amplitude_div_range']))
            self.anomaly_id = str(index)
            self.anomalies.append(index)
        return round(current*REFERENCE_OHM, 5), round(min(120.,max(-10.,deflection)), 2)
