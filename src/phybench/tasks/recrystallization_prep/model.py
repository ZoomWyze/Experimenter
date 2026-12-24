"""Local teaching solubility and conservative impurity partition, not property data."""
import math
import random

SOLVENTS = ('methanol', 'toluene')
# Certified dispenser conversions at 20 C; local teaching model, g/mL.
SOLVENT_DENSITY = {'methanol': .7918, 'toluene': .8669}
LEVELS = ('L1', 'L2', 'L3', 'L4')

class RecrystallizationPrepModel:
    def __init__(self, *, seed, difficulty):
        if difficulty not in LEVELS:
            raise ValueError('unsupported difficulty')
        rng = random.Random(int(seed) * 6151 + 1291)
        self.target_fraction = rng.uniform(.85, .91)
        self.drying_tau = {s: rng.uniform(3., 9.) for s in SOLVENTS}
        self.s20 = {s: rng.uniform(.025, .055) for s in SOLVENTS}
        self.k = {s: rng.uniform(.055, .070) for s in SOLVENTS}
        self.capture = {s: rng.uniform(.3, .8) for s in SOLVENTS}
        self.wash_tau = {s: rng.uniform(.18, .65) for s in SOLVENTS}
        self.wash_floor = {s: .03 for s in SOLVENTS}
        law = random.Random(int(seed) * 8179 + 431)
        self.curvature = {s: -law.uniform(.00020, .00035) if difficulty in ('L3','L4') else 0. for s in SOLVENTS}

    def solubility(self, solvent, temperature):
        dt = temperature - 20
        return self.s20[solvent] * math.exp(self.k[solvent] * dt + self.curvature[solvent] * dt**2)

    def melt(self, purity):
        # A monotone local impurity-depression proxy, not a phase diagram inversion.
        return 80.2 - 100 * (1 - purity), 80.2 + 30 * (1 - purity)


class DisplayFault:
    """One independently drawn acquisition artifact; replay never resamples it."""
    def __init__(self, seed, enabled):
        rng = random.Random(int(seed) * 10007 + 941)
        self.source = rng.choice(('residue','temperature','purity')) if enabled else None
        self.position = rng.randint(1,4)
        self.sign = rng.choice((-1,1))
        self.count = 0
        self.cache = {}
        self.records = []

    def value(self, source, specimen, group, value, delta):
        key = source, specimen
        if key not in self.cache:
            if source == self.source:
                self.count += 1
            bad = source == self.source and self.count == self.position
            self.cache[key] = value + self.sign*abs(delta) if bad else value, bad, group
        return self.cache[key][0]

    def record(self, source, specimen, row):
        value, bad, group = self.cache[source,specimen]
        self.records.append((row['reading_id'],source,specimen,group,value,bad))
