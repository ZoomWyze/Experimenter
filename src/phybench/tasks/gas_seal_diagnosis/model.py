"""Isothermal ideal gas and signed linear exchange through a seal."""
from phybench.core.sparse_observation import sparse_fault
import math
import numpy as np
from pathlib import Path
from .spec import TASK

R = 8.314462618
TEMPERATURE_K = 303.15
AMBIENT_PA = 101325.
DEAD_VOLUME_ML = 10.


class GasModel:
    def __init__(self,seed,difficulty):
        import json
        if difficulty not in ('L1','L2','L3','L4'): raise ValueError('unsupported experiment configuration')
        self.seed,self.difficulty=int(seed),difficulty
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v3.json').read_text())
        params=self.config['sampling']
        rng=np.random.default_rng(np.random.SeedSequence([seed,810]))
        self.n=float(rng.uniform(*params['gas_amount_mol_range']))
        self.k=float(rng.uniform(*params['leak_conductance_range']))
        leaking=bool(rng.integers(0,2))
        self.beta=float(rng.uniform(*params['pressure_dependence_range'])) if difficulty in ('L3','L4') else 0.
        if difficulty in ('L1','L2') and not leaking: self.k=0.
        self.initial_n,self.initial_k,self.initial_beta=self.n,self.k,self.beta
        assembly=np.random.default_rng(np.random.SeedSequence([seed,813]))
        self.optimal_compression=float(assembly.uniform(*params['optimal_compression_range']))
        self.anomalies=[]

    def assembled_conductance(self,compression):
        return 1e-14+8e-10*(compression-self.optimal_compression)**2

    def pressure(self,total_volume_ml):
        return self.n*R*TEMPERATURE_K/(total_volume_ml*1e-6)

    def advance(self,total_volume_ml,seconds,valve_open=False):
        volume = total_volume_ml*1e-6
        excess = self.pressure(total_volume_ml)-AMBIENT_PA
        decay = math.exp(-self.k*R*TEMPERATURE_K*seconds/volume)
        p = AMBIENT_PA if valve_open else AMBIENT_PA+excess*decay/(1+self.beta*abs(excess)/AMBIENT_PA*(1-decay))
        self.n = p*volume/(R*TEMPERATURE_K)

    def display_pressure(self,volume,index=0):
        pressure=self.pressure(volume)/1000
        rng=np.random.default_rng(np.random.SeedSequence([self.seed,index,812]))
        if self.difficulty in ('L2','L4') and sparse_fault(self.seed, 'gas_seal_diagnosis', index):
            pressure+=float(rng.choice([-1,1])*rng.uniform(*self.config['observation']['pressure_offset_kpa_range']))
            self.anomalies.append(index)
        resolution=self.config['noise']['pressure_resolution_kpa']
        return round(pressure/resolution)*resolution
