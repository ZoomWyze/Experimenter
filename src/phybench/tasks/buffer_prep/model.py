"""Charge-balance buffer chemistry; independent observation disturbances."""
import numpy as np
from phybench.tasks.titration.model import BURETTE_CAPACITY_ML, DROP_VOLUME_ML, MAX_SINGLE_ADDITION_ML, TITRANT_CONCENTRATION_M
ACID_NAME='acetate-containing buffer'
ACID_LABEL_M=.1000
ACID_ALIQUOT_ML=25.
WATER_ML=25.
TEXTBOOK_PKA=4.76
PH_TOLERANCE=.05
TARGET_PH_RANGE=(4.40,5.10)
BUFFER_DIFFICULTIES=('L1','L2','L3','L4')
def normalize_difficulty(value):
    level=str(value or 'L1').strip().upper()
    if level not in BUFFER_DIFFICULTIES:raise ValueError('buffer_prep difficulty must be one of '+', '.join(BUFFER_DIFFICULTIES))
    return level

def acid_volume(ph,acid_moles,pkas,initial_sodium=0.,base_volume_l=.050):
    h=10.**(-np.asarray(ph,dtype=float)); water=1e-14/h-h
    charge=sum(n/(1+h/(10.**-pka)) for n,pka in zip(acid_moles,pkas))
    return (charge-initial_sodium+water*base_volume_l)/(TITRANT_CONCENTRATION_M-water)*1000

class BufferModel:
    def __init__(self,*,seed,difficulty=None):
        self.seed=int(seed);self.difficulty=normalize_difficulty(difficulty)
        rng=np.random.default_rng(np.random.SeedSequence([seed,80603]))
        self.target_ph=round(round(rng.uniform(*TARGET_PH_RANGE)/.05)*.05,2)
        self.target_capacity=float(rng.uniform(6.,9.))
        science=np.random.default_rng(np.random.SeedSequence([seed,380609]))
        self.acid_moles=[.0025];self.pkas=[TEXTBOOK_PKA]
        if self.difficulty in ('L3','L4'):
            fraction=float(science.uniform(.45,.55))
            self.acid_moles=[.0025*fraction,.0025*(1-fraction)]
            self.pkas=[TEXTBOOK_PKA,float(science.uniform(6.0,6.3))]
        noise=np.random.default_rng(np.random.SeedSequence([seed,380610]))
        self._event_ordinals=noise.integers(1,24,size=3).tolist()
        self._offsets=(noise.choice([-1,1],size=3)*noise.uniform(.18,.32,size=3)).tolist()
        self._transient_key=None;self.disturbance_events={}
    def ph(self,titrant_ml,extra_water_ml=0.):
        low,high=0.,14.
        for _ in range(48):
            mid=(low+high)/2
            if acid_volume(mid,self.acid_moles,self.pkas,base_volume_l=.050+extra_water_ml/1000)<titrant_ml:low=mid
            else:high=mid
        return (low+high)/2
    def capacity(self,titrant_ml,extra_water_ml=0.):
        """Differential capacity in mmol/L/pH at retained pH and volume.

        beta = d(strong-base equivalents per litre)/dpH, including water.
        This is a fixed-volume derivative, not the slope along a diluted
        burette titration. The instrument measures a finite secant separately.
        """
        ph=self.ph(titrant_ml,extra_water_ml);h=10**-ph
        volume=(50+titrant_ml+extra_water_ml)/1000
        sites=sum(n*(h/(10**-pka))/(1+h/(10**-pka))**2 for n,pka in zip(self.acid_moles,self.pkas))
        return float(1000*np.log(10)*(sites/volume+h+1e-14/h))
    def challenge_ph(self,titrant_ml,extra_water_ml,charge_delta_m):
        """Fixed-volume charge balance with signed strong-base equivalents.

        Positive challenge adds Na+, negative challenge adds Cl-. The cell
        returns the unchanged retained solution after its two parallel tests.
        Concentrations are ideal; Kw=1e-14 at 25 C.
        """
        volume=(50+titrant_ml+extra_water_ml)/1000
        strong=.1*titrant_ml/1000/volume+charge_delta_m
        low,high=-2.,16.
        for _ in range(64):
            mid=(low+high)/2;h=10**-mid
            anions=sum(n/volume/(1+h/10**-pka) for n,pka in zip(self.acid_moles,self.pkas))
            if anions+1e-14/h-h<strong:low=mid
            else:high=mid
        return (low+high)/2
    def volume_for_ph(self,target_ph):return float(acid_volume(target_ph,self.acid_moles,self.pkas))
    def delivered_volume(self,requested_ml,*,beaker_id,addition):return float(requested_ml)
    def initial_burette_reading(self,beaker_id):
        rng=np.random.default_rng(np.random.SeedSequence([self.seed,beaker_id,317]))
        return float(round(round(rng.uniform(.1,2.5)/.05)*.05,2))
    def ph_meter_reading(self,true_ph,*,beaker_id,reading):
        key=(beaker_id,reading)
        if self.difficulty in ('L2','L4') and reading==self._event_ordinals[beaker_id]:
            self.disturbance_events[key]=self._offsets[beaker_id];self._transient_key=key
        return round(min(14,max(0,true_ph+self.disturbance_events.get(key,0.))),2)
    def truth(self):
        return dict(target_ph=self.target_ph,
            acid=ACID_NAME,acid_moles=self.acid_moles,pkas=self.pkas,
            required_naoh_ml=self.volume_for_ph(self.target_ph),titrant_concentration_M=TITRANT_CONCENTRATION_M,
            acid_aliquot_ml=ACID_ALIQUOT_ML,water_ml=WATER_ML)
