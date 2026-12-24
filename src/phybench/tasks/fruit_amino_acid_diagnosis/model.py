"""Conservative native/spike preparation with independent display errors."""
from phybench.core.sparse_observation import sparse_fault
import json
from pathlib import Path
import numpy as np
LEVELS = ('L1','L2','L3','L4')
ANALYTE_UMOL_PER_G=100.0
SPIKE_UMOL=20.0
PEAK_RESPONSE=800.0
BLANK_AREA=12.0
FAMILIES=('baseline','extraction_loss','unwanted_retention','matrix_suppression','nonlinear_matrix_response')
class FruitPrepModel:
    def __init__(self,seed,difficulty):
        if difficulty not in LEVELS:raise ValueError('unsupported experiment configuration')
        self.seed,self.difficulty=int(seed),difficulty
        self.config=json.loads((Path(__file__).parent/'configs/result_only_v3.json').read_text())
        r=np.random.default_rng([self.seed,70031])
        self.analyte_per_g=float(r.uniform(92,108));self.extraction=float(r.uniform(.96,.98))
        self.retention=float(r.uniform(.015,.035));self.pigment_pass=float(r.uniform(.025,.045))
        self.pigment_per_g=float(r.uniform(.8,1.));self.beta=float(r.uniform(4,6));self.gamma=0.
        self.family=str(r.choice(FAMILIES[:4]))
        if self.family=='extraction_loss':self.extraction=float(r.uniform(.48,.62))
        if self.family=='unwanted_retention':self.retention=float(r.uniform(.35,.48))
        if self.family=='matrix_suppression':self.pigment_pass=float(r.uniform(.65,.85))
        if difficulty in ('L3','L4'):
            self.family='nonlinear_matrix_response';self.extraction=float(r.uniform(.96,.98))
            self.retention=float(r.uniform(.015,.035));self.pigment_pass=float(r.uniform(.65,.85))
            self.gamma=float(r.uniform(25,45))
        self.acquisitions=0;self.anomalies=[]
    def extraction_fraction(self,method,residue=False):
        return .98 if residue else self.extraction if method=='shake' else 1-(1-self.extraction)**5
    def retention_fraction(self,ph):return self.retention*(.04+.96*(ph-2)/2.5)
    def pigment_fraction(self,column_type):return self.pigment_pass*(1 if column_type=='anion_exchange' else .035)
    def response_factor(self,pigment,volume):
        p=pigment/volume
        return 1/(1+self.beta*p+self.gamma*p*p)
    def peak(self,concentration,factor):
        event=self.acquisitions;self.acquisitions+=1
        value=BLANK_AREA+PEAK_RESPONSE*concentration*factor
        r=np.random.default_rng([self.seed,event,570031])
        if self.difficulty in ('L2','L4') and sparse_fault(self.seed, 'fruit_amino_acid_diagnosis', event):
            value+=float(r.choice([-1,1])*r.uniform(*self.config['observation']['offset_area']));self.anomalies.append(event)
        return float(round(value))
    def truth(self):
        return dict(family=self.family,extraction_fraction=self.extraction,retention_fraction=self.retention,
            pigment_pass_fraction=self.pigment_pass,native_umol_per_g=self.analyte_per_g,matrix_response_coefficients=[1.,self.beta,self.gamma])
