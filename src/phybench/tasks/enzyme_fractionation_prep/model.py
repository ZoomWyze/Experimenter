"""Conserved finite fractions and a declared local salting-out approximation."""
from dataclasses import dataclass,field
import math
import numpy as np
MW=132.14
ACTIVITY_TEMPERATURE_C=25.
LEVELS=('L1','L2','L3','L4')
def saturation(volume,salt,temperature):return salt*1000/(volume*(3900+8.75*temperature)) if volume>0 else 0.
def salt_mass(volume,salt,temperature,target):
    c=3900+8.75*temperature
    return (target*c*volume/1000-salt)/(1000/MW-target*c*.54/1000)
@dataclass
class Batch:
    volume:float
    protein:np.ndarray
    salt:float=0.
    temperature:float=4.
    kind:str='liquid'
    route:list=field(default_factory=list)
    revision:int=0
class Model:
    def __init__(self,seed,difficulty):
        if difficulty not in LEVELS:raise ValueError('unsupported experiment configuration')
        rng=np.random.default_rng([int(seed),941])
        self.initial=np.array([rng.uniform(18,22),rng.uniform(28,32),0.]);self.initial[2]=self.initial[1]
        self.theta=rng.uniform(.4,.68);self.good=int(rng.integers(2));self.narrow=rng.uniform(.02,.05)
        self.gaps=[rng.uniform(.28,.36),rng.uniform(.28,.36)];self.difficulty=difficulty
        self.inhibition=rng.uniform(10.,22.)
    def thresholds(self,t):
        g=np.array(self.gaps)
        if self.difficulty in ('L3','L4'):
            factor=(t-4)/16 if self.good else (20-t)/16
            g=self.narrow+(g-self.narrow)*factor
        return np.array([self.theta,self.theta-g[0],self.theta+g[1]])
    def activity_fraction(self,b):
        # Reversible inhibition in the actual retained salt matrix; full
        # intrinsic activity is 100 U per mg E. No fictitious damage history.
        return 1/(1+self.inhibition*saturation(b.volume,b.salt,ACTIVITY_TEMPERATURE_C))
    def dissolved(self,b):
        if b.volume<=0:return np.zeros(3)
        s=saturation(b.volume,b.salt,b.temperature)
        return np.minimum(b.protein,b.volume*np.exp(18*(self.thresholds(b.temperature)-s)))
    def truth(self):
        is_unknown=self.difficulty in ('L3','L4')
        return dict(model_family='temperature_dependent_gaps' if is_unknown else 'constant_gaps',theta_E=self.theta,good_endpoint=20 if self.good else 4,gaps=self.gaps,narrow_gap=self.narrow if is_unknown else None,initial_protein_mg=self.initial.tolist())
def split_phase(model,b):
    soluble=model.dissolved(b);solid=b.protein-soluble
    entrained=min(.1,.02*b.volume);fraction=entrained/b.volume
    supernatant=Batch(b.volume-entrained,soluble*(1-fraction),b.salt*(1-fraction),b.temperature,'liquid',list(b.route))
    pellet=Batch(entrained,solid+soluble*fraction,b.salt*fraction,b.temperature,'pellet',list(b.route))
    return supernatant,pellet
