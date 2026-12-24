"""Single-phase kinematic powder diffraction. nm and degrees; no display effects."""
import itertools
import numpy as np
HKL = np.array([x for x in itertools.product(range(-5, 6), repeat=3) if any(x)])
A_RANGE_NM = (0.38, 0.43)
TETRAGONAL_RATIO_RANGE = (1.035, 1.075)
ZERO_RANGE_DEG = (-0.12, 0.12)

def specimen_admitted(a, c, centering, zero):
    """Enrollment domain, distinct from the wider inverse/search domain."""
    return (A_RANGE_NM[0] <= a <= A_RANGE_NM[1] and centering in ('P','I')
            and ZERO_RANGE_DEG[0] <= zero <= ZERO_RANGE_DEG[1]
            and (c == a or TETRAGONAL_RATIO_RANGE[0] <= c/a <= TETRAGONAL_RATIO_RANGE[1]))

def reflections(a_nm, c_nm, centering, wavelength_nm=0.15406):
    indices = HKL if centering == 'P' else HKL[HKL.sum(axis=1) % 2 == 0]
    invd2 = (indices[:, 0] ** 2 + indices[:, 1] ** 2) / a_nm ** 2 + indices[:, 2] ** 2 / c_nm ** 2
    sine = wavelength_nm * np.sqrt(invd2) / 2
    angles = 2 * np.degrees(np.arcsin(sine[(sine > 0) & (sine < 1)]))
    angles = angles[(angles > 10) & (angles < 125)]
    positions, counts = np.unique(np.round(angles, 8), return_counts=True)
    return list(zip(positions, counts))

def spectrum(a_nm, c_nm, centering, wavelength_nm, start, stop, resolution, offset=0.0):
    """Resolution-limited peak centroid instrument; no indexing or phase matching."""
    groups = []
    for angle, weight in reflections(a_nm, c_nm, centering, wavelength_nm):
        angle += offset
        if not start <= angle <= stop:
            continue
        if groups and angle - groups[-1][-1][0] < resolution:
            groups[-1].append((angle, weight))
        else:
            groups.append([(angle, weight)])
    return np.array([sum((a * w for a, w in g)) / sum((w for _, w in g)) for g in groups])

class Model:

    def __init__(self, seed, difficulty):
        rng = np.random.default_rng(np.random.SeedSequence([seed, 111001, 3 if difficulty in ('L3', 'L4') else 1]))
        self.a = float(rng.uniform(*A_RANGE_NM))
        self.c = self.a * (float(rng.uniform(*TETRAGONAL_RATIO_RANGE)) if difficulty in ('L3', 'L4') else 1.0)
        self.centering = ('P', 'I')[seed % 2]
        self.offset = float(rng.uniform(*ZERO_RANGE_DEG))
        if not specimen_admitted(self.a,self.c,self.centering,self.offset):
            raise ValueError('Generated specimen is outside the enrollment domain')

    def truth(self):
        return dict(a_nm=self.a, c_nm=self.c, centering=self.centering, symmetry='tetragonal' if self.a != self.c else 'cubic', zero_deg=self.offset)
