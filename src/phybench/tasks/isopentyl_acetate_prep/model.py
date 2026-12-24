"""Conserved local teaching model; coefficients are not measured plant properties."""
from dataclasses import dataclass, field
import math
import numpy as np

COMPONENTS = ('acetic_acid', 'isopentyl_alcohol', 'isopentyl_acetate', 'water', 'sulfuric_acid')
MW = np.array([60.052, 88.150, 130.187, 18.015, 98.079])
MOLAR_VOLUME = np.array([57., 108., 149., 18., 54.])
STOICH = np.array([-1., -1., 1., 1., 0.])
VOLATILITY = np.array([5., 5.5, 1., 18., 0.])
PARTITION = np.array([.08, 2., 45., .012, .001])
LEVELS = ('L1','L2','L3','L4')

@dataclass
class Batch:
    moles: np.ndarray
    kind: str = 'reaction'
    revision: int = 0
    elapsed: float = 0.
    acid_added: float = 0.
    origin: str = 'feed'
    route: list = field(default_factory=list)

    @property
    def mass(self):
        return float(self.moles @ MW)

    @property
    def volume(self):
        return float(self.moles @ MOLAR_VOLUME)

    @property
    def fractions(self):
        return self.moles * MW / max(self.mass, 1e-15)

def extent_at_equilibrium(moles, constant):
    a, b, e, w = moles[:4]
    lo, hi = -min(e, w), min(a, b)
    for _ in range(64):
        x = (lo + hi) / 2
        if (e+x)*(w+x) > constant*(a-x)*(b-x):
            hi = x
        else:
            lo = x
    return (lo + hi) / 2

def react(batch, constant, tau, minutes):
    x = extent_at_equilibrium(batch.moles, constant) * (-math.expm1(-minutes/tau))
    batch.moles = batch.moles + STOICH*x
    batch.elapsed += minutes
    batch.revision += 1

def wash_split(batch, volume_ml):
    total = batch.moles.copy()
    total[3] += volume_ml / MOLAR_VOLUME[3]
    organic_volume = max(1., float(batch.moles[[0, 1, 2]] @ MOLAR_VOLUME[[0, 1, 2]]))
    retained = PARTITION*organic_volume/(PARTITION*organic_volume+volume_ml)
    upper = total*retained
    return upper, total-upper, total

def distill(batch, mass_g):
    """Finite pot depletion with effective multistage relative volatilities."""
    pot = batch.moles.copy()
    collected = np.zeros(5)
    remaining = mass_g
    temperature_weight = 0.
    while remaining > 1e-9:
        weighted = pot*VOLATILITY
        if weighted.sum() < 1e-12:
            raise ValueError('insufficient volatile material')
        vapor = weighted/weighted.sum()
        step = min(.025, remaining)
        dn = step/float(vapor @ MW)*vapor
        scale = min(1., min((pot[i]/dn[i] for i in range(5) if dn[i] > 0), default=1.))
        if scale < .999:
            step *= scale
            dn *= scale
        if step < 1e-10:
            raise ValueError('insufficient volatile material')
        pot -= dn
        collected += dn
        remaining -= step
        temperature_weight += step*float(vapor @ np.array([118.1, 131.1, 142., 100., 337.]))
    return pot, collected, temperature_weight/mass_g

class Model:
    def __init__(self, seed, difficulty):
        if difficulty not in LEVELS:
            raise ValueError('unsupported difficulty')
        rng = np.random.default_rng([int(seed), 71531])
        self.initial = np.array([rng.uniform(.10, .28), rng.uniform(.12, .22), 0., rng.uniform(.003, .040), .0015])
        self.base_constant = rng.uniform(3.5, 4.5)
        self.constant = self.base_constant
        self.tau = rng.uniform(4., 6.)
        self.gains = rng.uniform(.9, 1.1, 2)
        self.offsets = rng.uniform(.02, .08, 2)
        law = np.random.default_rng([int(seed), 91813])
        self.activity_slope = float(law.uniform(.35,.55)) if difficulty in ('L3','L4') else 0.

    def equilibrium_constant(self, moles):
        # q is conserved by reaction and proportional sampling, changed by dosing.
        # This is a local activity proxy, not a change in thermodynamic K.
        q = float((moles[0]+moles[2])/max(moles[1]+moles[2],1e-15))
        return self.base_constant/(1+self.activity_slope*q)

    def advance(self, batch, minutes):
        react(batch, self.equilibrium_constant(batch.moles), self.tau, minutes)

    def channels(self, moles):
        mass = float(moles @ MW)
        f = moles*MW/max(mass, 1e-15)
        return (float(self.offsets[0]+self.gains[0]*100*f[2]),
                float(self.offsets[1]+self.gains[1]*100*f[1]),
                float(56105.6*(moles[0]+2*moles[4])/max(mass, 1e-15)),
                float(100*f[3]))

    def truth(self):
        return dict(equilibrium_constant=self.constant, activity_slope=self.activity_slope, relaxation_time_min=self.tau,
                    initial_moles=self.initial.tolist(), gc_gains=self.gains.tolist(),
                    gc_offsets=self.offsets.tolist(), model='local-composition-activity-v3')
