"""Analytic capacitor dynamics including the voltmeter's parallel input load."""
from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault
import math
from itertools import combinations
import numpy as np

LEVELS=('L1','L2','L3','L4')
COMPONENT_FAULTS=('resistor_drift','capacitance_loss','capacitor_leakage',
                  'sensor_offset','poor_contact')
FAULTS=('none',)+COMPONENT_FAULTS
FAULT_PAIRS=tuple(combinations(COMPONENT_FAULTS,2))
FAULT_TYPES=FAULTS+('nonlinear_leakage',)
METER_OHM=10_000_000.
REFERENCE_OHM=22_000.
NOMINAL_C_F=.001


def nominal_resistance(seed):
    return float(np.random.default_rng(int(seed)+93113).integers(10,15)*1000)


def response(r,source_v,initial_v,t,c,g,q):
    # C*dV/dt=Vs/R-(1/R+G+1/Rmeter)*V-q*V**2, all SI.
    b=(1/r+g+1/METER_OHM)/c;drive=source_v/(r*c)
    if q<1e-20:
        steady=drive/b;return steady+(initial_v-steady)*math.exp(-b*t)
    a=q/c;rate=math.sqrt(b*b+4*a*drive)
    positive=2*drive/(b+rate);negative=-(b+rate)/(2*a)
    w=(initial_v-positive)/(initial_v-negative)*math.exp(-rate*t)
    return (positive-w*negative)/(1-w)

class RCModel:
    def __init__(self,seed,difficulty):
        import json
        from pathlib import Path
        if difficulty not in LEVELS:raise ValueError('unsupported experiment configuration')
        self.seed,self.difficulty=int(seed),difficulty
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v5.json').read_text())
        cfg=self.config['sampling'];rng=np.random.default_rng([self.seed,95107])
        self.nominal_r=nominal_resistance(seed)
        self.r=self.nominal_r*float(rng.uniform(*cfg['resistance_ratio']))
        self.c=NOMINAL_C_F*float(rng.uniform(*cfg['capacitance_ratio']))
        self.leak_ohm=100_000_000.;self.sensor_offset=0.;self.contact_ohm=0.;self.q=0.
        self.fault=str(rng.choice(FAULTS))
        if self.fault=='resistor_drift':self.r*=float(rng.uniform(*cfg['resistor_drift']))
        elif self.fault=='capacitance_loss':self.c*=float(rng.uniform(*cfg['capacitance_loss']))
        elif self.fault=='capacitor_leakage':self.leak_ohm=float(rng.uniform(*cfg['leakage_ohm']))
        elif self.fault=='sensor_offset':self.sensor_offset=float(rng.choice([-1,1])*rng.uniform(*cfg['sensor_offset_v']))
        elif self.fault=='poor_contact':self.contact_ohm=float(rng.uniform(*cfg['contact_ohm']))
        if difficulty in ('L3','L4'):
            self.fault='nonlinear_leakage';self.r=self.nominal_r*float(rng.uniform(*cfg['resistance_ratio']))
            self.c=NOMINAL_C_F*float(rng.uniform(*cfg['capacitance_ratio']))
            self.leak_ohm=100_000_000.;self.sensor_offset=0.;self.contact_ohm=0.
            self.q=float(rng.uniform(*cfg['nonlinear_leak_ua_per_v2']))*1e-6
        self.source_gain=float(np.random.default_rng([self.seed,95111]).uniform(.98,1.02));self.anomalies=[];self.display_index=0;self.anomaly_id=None
        self.initial=dict(resistance_ohm=self.r,capacitance_uf=self.c*1e6,leakage_us=1e6/self.leak_ohm,
                          fault_type=self.fault,sensor_offset_v=self.sensor_offset,contact_resistance_ohm=self.contact_ohm,
                          leak_current_coefficients=[1e6/self.leak_ohm,self.q*1e6])
    def response(self,r,source_v,initial_v,t):return response(r,source_v,initial_v,t,self.c,1/self.leak_ohm,self.q)
    def voltage_display(self,value,*,suspect=False):
        index=self.display_index;self.display_index+=1
        rng=np.random.default_rng([self.seed,index,595107]);value+=self.sensor_offset
        if self.difficulty in ('L2','L4') and sparse_fault(self.seed, 'rc_circuit_fault', index):
            value+=float(rng.choice([-1,1])*rng.uniform(*self.config['observation']['offset_magnitude_v']))
            self.anomalies.append(index)
        return round(float(value),3)
