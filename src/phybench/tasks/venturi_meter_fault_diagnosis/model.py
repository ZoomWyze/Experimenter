"""Paired pressure-channel science with independent display-event errors."""
from phybench.core.sparse_observation import sparse_fault
import math,json
from pathlib import Path
import numpy as np
FAULTS=('normal','zero_offset','slow_line','nonlinear_line')
PRESSURE_SCALE_PA=3500.
class VenturiModel:
    def __init__(self,seed,difficulty):
        self.seed,self.difficulty=int(seed),str(difficulty or 'L1').upper()
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v3.json').read_text())
        if self.difficulty not in self.config['levels']:raise ValueError('unsupported experiment configuration')
        ranges=self.config['sampling'];rng=np.random.default_rng([seed,591])
        self.a=float(rng.uniform(*ranges['a_range']));self.b=float(rng.uniform(*ranges['b_range']))
        self.tau=float(rng.uniform(*ranges['normal_tau_range']));self.offset=0.;self.curvature=0.
        self.power=int(rng.choice([2,3]));self.fault=str(rng.choice(FAULTS[:3]))
        if self.difficulty in ('L3','L4'):
            self.fault='nonlinear_line'
            self.curvature=float(rng.choice([-1,1])*rng.uniform(*ranges['curvature_fraction_range']))
        elif self.fault=='slow_line':self.tau=float(rng.uniform(*ranges['slow_tau_range']))
        elif self.fault=='zero_offset':self.offset=float(rng.choice([-1,1])*rng.uniform(*ranges['offset_magnitude_range']))
        self.initial_tau,self.initial_offset,self.initial_curvature=self.tau,self.offset,self.curvature
        self.flow=self.channel=0.;self.display_index=0;self.anomalies=[]
    def pressure(self):return self.a*self.flow+self.b*self.flow**2
    def coefficients(self,original=False):
        row=[self.initial_offset if original else self.offset,PRESSURE_SCALE_PA,0.,0.]
        row[self.power]=PRESSURE_SCALE_PA*(self.initial_curvature if original else self.curvature)
        return row
    def target(self,pressure):
        return pressure+PRESSURE_SCALE_PA*self.curvature*(pressure/PRESSURE_SCALE_PA)**self.power
    def advance(self,seconds):
        if not math.isfinite(seconds) or seconds<0:raise ValueError('duration must be finite and nonnegative')
        target=self.target(self.pressure())
        self.channel=target+(self.channel-target)*math.exp(-seconds/self.tau)
    def display(self,value,resolution=1.):return round(value/resolution)*resolution
    def display_working(self,index):
        value=self.channel+self.offset
        rng=np.random.default_rng([self.seed,index,592])
        if self.difficulty in ('L2','L4') and sparse_fault(self.seed, 'venturi_meter_fault_diagnosis', index):
            value+=float(rng.choice([-1,1])*rng.uniform(*self.config['observation']['working_offset_pa_range']))
            self.anomalies.append(index)
        return self.display(value)
class VenturiMeterFaultDiagnosisModel(VenturiModel):
    def __init__(self,*,seed,difficulty=None):
        super().__init__(seed,difficulty);self.public={}
    def truth(self):return {'a':self.a,'b':self.b,'fault':self.fault}
