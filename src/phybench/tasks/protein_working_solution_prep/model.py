"""BSA mass/volume accounting and bounded teaching Bradford response."""
import random

LEVELS = ('L1', 'L2', 'L3', 'L4')

class ProteinWorkingSolutionPrepModel:
    def __init__(self, *, seed, difficulty):
        if difficulty not in LEVELS:
            raise ValueError('unsupported experiment configuration')
        rng = random.Random(int(seed) * 7919 + 811)
        self.gain = rng.uniform(.90, 1.10)
        self.offset_ul = rng.uniform(-3., 3.)
        self.stock = rng.uniform(1.4, 2.6)
        self.slope = rng.uniform(.7, .95)
        self.blank = rng.uniform(.015, .035)
        self.target_concentration = random.Random(int(seed)*19237+1061).uniform(.14,.26)
        # The known law is linear in protein concentration with no matrix term.
        # Unknown-law episodes violate that structure, rather than resampling a
        # parameter that was already free in the baseline model.
        self.beta = rng.uniform(2., 4.) if difficulty in ('L3', 'L4') else 0.

    def delivered(self, setting):
        return self.gain * setting + self.offset_ul if setting else 0.

    def absorbance(self, concentration, matrix_fraction):
        return self.blank + self.slope * concentration / (1 + self.beta * matrix_fraction)
