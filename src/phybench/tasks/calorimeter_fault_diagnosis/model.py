"""Lumped calorimetry with shared probe lag and optional nonlinear heat loss."""
from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault
import json,math
from pathlib import Path
import numpy as np
LEVELS=('L1','L2','L3','L4')
FAULTS=('none','probe','insulation','nonlinear_insulation')
WATER_C=4.18
AMBIENT=20.
_NODES,_WEIGHTS=np.polynomial.legendre.leggauss(48)

def temperature_excess(initial,t,capacity,loss,power,quadratic=0.):
    t=np.asarray(t,dtype=float)
    if quadratic<1e-16:
        steady=power/loss
        return steady+(initial-steady)*np.exp(-loss*t/capacity)
    rate=np.sqrt(loss*loss+4*quadratic*power)/capacity
    positive=2*power/(loss+rate*capacity)
    negative=-(loss+rate*capacity)/(2*quadratic)
    w=(initial-positive)/(initial-negative)*np.exp(-rate*t)
    return (positive-w*negative)/(1-w)

def advance(temperature,probe,seconds,capacity,loss,tau,power,quadratic=0.):
    x=temperature-AMBIENT;z=probe-AMBIENT;t=float(seconds)
    actual=float(temperature_excess(x,t,capacity,loss,power,quadratic))
    if not t:return temperature,probe
    if quadratic<1e-16:
        rate=loss/capacity;steady=power/loss;e=math.exp(-rate*t);q=math.exp(-t/tau)
        ratio=(e-q)/(1-rate*tau) if abs(1-rate*tau)>1e-8 else (t/tau)*q
        observed=steady+(z-steady)*q+(x-steady)*ratio
    else:
        upper=min(t/tau,45.);u=(_NODES+1)*upper/2
        values=temperature_excess(x,t-tau*u,capacity,loss,power,quadratic)
        observed=z*math.exp(-t/tau)+float(np.dot(_WEIGHTS,np.exp(-u)*values))*upper/2
    return AMBIENT+actual,AMBIENT+observed

class CalorimeterFaultDiagnosisModel:
    def __init__(self,*,seed,difficulty=None):
        self.seed=int(seed);self.difficulty=str(difficulty or 'L1').upper()
        if self.difficulty not in LEVELS:raise ValueError('unsupported experiment configuration')
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v3.json').read_text())
        cfg=self.config['sampling'];rng=np.random.default_rng([self.seed,83031])
        fault=str(rng.choice(FAULTS[:3]));cup=float(rng.uniform(*cfg['cup_j_k']))
        loss=float(rng.uniform(*(cfg['fault_loss_w_k'] if fault=='insulation' else cfg['normal_loss_w_k'])))
        tau=float(rng.uniform(*(cfg['fault_tau_s'] if fault=='probe' else cfg['normal_tau_s'])))
        quadratic=0.
        if self.difficulty in ('L3','L4'):
            fault='nonlinear_insulation';loss=float(rng.uniform(*cfg['normal_loss_w_k']))
            tau=float(rng.uniform(*cfg['normal_tau_s']));quadratic=float(rng.uniform(*cfg['quadratic_loss_w_k2']))
        self.hidden=dict(cup_heat_capacity_j_k=cup,heat_loss_w_k=loss,probe_time_constant_s=tau,
            fault=fault,solid_specific_heat_j_kg_k=float(rng.uniform(*cfg['solid_j_kg_k'])),
            heat_loss_coefficients=[loss,quadratic])
        self.anomalies=[];self.display_index=0;self.anomaly_id=None
    def display(self,value):
        index=self.display_index;self.display_index+=1;rng=np.random.default_rng([self.seed,index,583031])
        if self.difficulty in ('L2','L4') and sparse_fault(self.seed, 'calorimeter_fault_diagnosis', index):
            value+=float(rng.choice([-1,1])*rng.uniform(*self.config['observation']['offset_magnitude_c']))
            self.anomalies.append(index)
        return round(round(value/.02)*.02,2)
    def truth(self):
        import copy
        return copy.deepcopy(self.hidden)
