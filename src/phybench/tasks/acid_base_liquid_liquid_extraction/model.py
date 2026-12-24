"""Neutral-species partition, optional cooperative speciation and batch ledger."""
from __future__ import annotations
import random
from .contract import RECOVERY_MIN, PURITY_MIN

LEVELS = ('L1', 'L2', 'L3', 'L4')

class ExtractionModel:
    def __init__(self, seed, difficulty=None):
        self.seed = int(seed)
        self.difficulty = str(difficulty or "L1").upper()
        if self.difficulty not in LEVELS:
            raise ValueError("unknown experiment condition")
        rng = random.Random(self.seed * 7919 + 341)
        self.kd_a, self.kd_b = rng.uniform(7, 11), rng.uniform(3, 5)
        self.pka_a = 4.8 + rng.uniform(-.08, .08)
        self.pka_b = 7.4 + rng.uniform(-.08, .08)
        self.affinity_shift = rng.uniform(-.8, .8)
        self.pka_a += self.affinity_shift
        self.pka_b += self.affinity_shift
        structure = random.Random(self.seed * 7919 + 12341)
        # A second protonation equilibrium adds a quadratic inverse-D term.
        # No choice of the original K,pKa can absorb that structural change.
        self.second_pka_a = structure.uniform(5.0, 5.4) + self.affinity_shift if self.difficulty in ('L3', 'L4') else None
        anomaly_rng = random.Random(self.seed * 7919 + 9341)
        self.anomaly_contact = anomaly_rng.choice((1, 2))
        self.anomaly_phase = anomaly_rng.choice(('organic', 'aqueous'))
        self.anomaly_scale = anomaly_rng.choice((.78, 1.22))
        self.anomaly_position = anomaly_rng.choice((1, 2))
        self.ph = 4.8
        self.aqueous = [100.0, 100.0]
        self.organic = [0.0, 0.0]
        self.product = [0.0, 0.0]
        self.waste = [0.0, 0.0]
        self.solvent_used = self.active_volume = self.product_volume = self.waste_volume = 0.0
        self.equilibrated = False
        self.contacts = []
        self.pending_start_sequence = None

    def partition(self, ph, volume_ml):
        extra = 10**(self.pka_a+self.second_pka_a-2*ph) if self.second_pka_a is not None else 0.
        da = self.kd_a / (1 + 10**(self.pka_a-ph) + extra)
        db = self.kd_b / (1 + 10**(self.pka_b-ph))
        return [d*volume_ml/(20+d*volume_ml) for d in (da, db)]

    def equilibrate(self, sequence):
        if self.equilibrated:
            return False
        before = list(self.aqueous)
        fractions = self.partition(self.ph, self.active_volume)
        self.organic = [m*f for m, f in zip(before, fractions)]
        self.aqueous = [m-o for m, o in zip(before, self.organic)]
        self.contacts.append({"contact_id": len(self.contacts)+1, "ph": self.ph,
            "volume_ml": self.active_volume, "before": before, "organic": list(self.organic),
            "aqueous": list(self.aqueous), "sequence": sequence,
            "start_sequence": self.pending_start_sequence, "separated_sequence": None})
        self.equilibrated = True
        self.assert_conserved()
        return True

    def separate(self, destination, sequence):
        pool = self.product if destination == "product" else self.waste
        for i in range(2):
            pool[i] += self.organic[i]
        if destination == "product":
            self.product_volume += self.active_volume
        else:
            self.waste_volume += self.active_volume
        self.contacts[-1].update(destination=destination, separated_sequence=sequence)
        self.organic = [0.0, 0.0]
        self.active_volume = 0.0
        self.equilibrated = False
        self.pending_start_sequence = None
        self.assert_conserved()

    def assert_conserved(self):
        for i in range(2):
            assert abs(sum(pool[i] for pool in (self.aqueous, self.organic, self.product, self.waste))-100) < 1e-8
        assert abs(self.solvent_used-self.active_volume-self.product_volume-self.waste_volume) < 1e-8

    def truth(self):
        recovery = self.product[0]/100
        purity = self.product[0]/sum(self.product) if sum(self.product) else 0.0
        return {"recovery": recovery, "purity": purity,
            "classification": "balanced" if recovery >= RECOVERY_MIN and purity >= PURITY_MIN else "tradeoff",
            "solvent_used_ml": self.solvent_used,
            "aqueous_mg": list(self.aqueous), "organic_mg": list(self.organic),
            "product_mg": list(self.product), "waste_mg": list(self.waste),
            "pka_a": self.pka_a, "pka_b": self.pka_b, "kd_a": self.kd_a, "kd_b": self.kd_b,
            "second_pka_a": self.second_pka_a, "affinity_shift": self.affinity_shift}
