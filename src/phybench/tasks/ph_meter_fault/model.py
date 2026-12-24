"""Hidden calibration fault of a pH meter, plus standard buffers and an unknown sample."""

from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault

import numpy as np

STANDARDS = {f"buffer_{value}":float(value) for value in range(4,11)}
SOLUTIONS = (*STANDARDS, "sample")
# Commercial colour-coded buffers: pH 4 red, pH 7 yellow, pH 10 blue; the sample is clear.
SOLUTION_COLORS = {
    "buffer_4": ((0.86, 0.16, 0.14), 0.75),
    "buffer_7": ((0.95, 0.80, 0.12), 0.70),
    "buffer_10": ((0.14, 0.36, 0.86), 0.75),
    "sample": ((0.97, 0.985, 1.0), 0.0),
}
for _ph in (5,6,8,9):
    SOLUTION_COLORS[f'buffer_{_ph}']=((.25+.055*(_ph-4),.55,.65-.04*(_ph-4)),.65)
FAULT_TYPES = ("none", "offset", "slope", "offset_and_slope", "nonlinear_response")
MAX_MEASUREMENTS_PER_SOLUTION = 20
BEAKER_VOLUME_ML = 50.0
FAULT_DIFFICULTIES = ("L1", "L2", "L3", "L4")


def normalize_difficulty(value: str | None) -> str:
    level = str(value or "L1").strip().upper()
    if level not in FAULT_DIFFICULTIES:
        raise ValueError("unsupported experiment configuration")
    return level


class PhMeterFaultModel:
    def __init__(self,*,seed,difficulty=None):
        import json
        from pathlib import Path
        self.seed=int(seed);self.difficulty=normalize_difficulty(difficulty)
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v5.json').read_text())
        cfg=self.config['sampling'];rng=np.random.default_rng([self.seed,62011])
        offset=float(rng.choice([-1,1])*rng.uniform(*cfg['offset_magnitude']))
        slope=float(rng.uniform(*(cfg['slope_low'] if rng.random()<.5 else cfg['slope_high'])))
        self.sample_ph=float(rng.uniform(*cfg['sample_ph']))
        self.fault_type=str(rng.choice(FAULT_TYPES[:4]))
        self.offset=offset if self.fault_type in ('offset','offset_and_slope') else 0.
        self.slope=slope if self.fault_type in ('slope','offset_and_slope') else 1.
        self.curvature=0.
        self.cubic=0.
        if self.difficulty in ('L3','L4'):
            self.fault_type='nonlinear_response';self.offset=offset;self.slope=slope
            self.curvature=float(rng.choice([-1,1])*rng.uniform(*cfg['curvature_magnitude']))
            if rng.random()<.5:
                self.cubic=float(rng.choice([-1,1])*rng.uniform(*cfg['cubic_magnitude']))
        self.anomalies=[];self.anomaly_id=None
    def true_ph(self,solution):return self.sample_ph if solution=='sample' else STANDARDS[solution]
    def response(self,ph):
        x=ph-7.;return 7.+self.offset+self.slope*x+self.curvature*x*x+self.cubic*x**3
    def display(self,solution,index):
        value=self.response(self.true_ph(solution));rng=np.random.default_rng([self.seed,index,262011])
        if self.difficulty in ('L2','L4') and sparse_fault(self.seed, 'ph_meter_fault', index):
            value+=float(rng.choice([-1,1])*rng.uniform(*self.config['observation']['offset_magnitude_ph']))
            self.anomalies.append(index)
        return round(value,2)
    def truth(self):
        return dict(fault_type=self.fault_type,offset_ph=self.offset,slope=self.slope,sample_ph=self.sample_ph,
                    response_coefficients=[7.+self.offset,self.slope,self.curvature,self.cubic],standards=dict(STANDARDS))
