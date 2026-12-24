"""Restriction-site model with conserved mass and explicit linear-fragment lineage."""
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class Fragment:
    length: float
    sites_a: tuple
    sites_b: tuple
    mass_ng: float

def circular_digest(length, a, b, enzymes, mass_ng=500.0):
    cuts = sorted(set((list(a) if 'A' in enzymes else []) + (list(b) if 'B' in enzymes else [])))
    if not cuts:
        raise ValueError('uncut circular DNA is not calibrated as linear fragments')
    out = []
    for i, start in enumerate(cuts):
        size = (cuts[(i + 1) % len(cuts)] - start) % length or length
        out.append(Fragment(size, tuple(sorted(((v - start) % length for v in a if 0 < (v - start) % length < size))), tuple(sorted(((v - start) % length for v in b if 0 < (v - start) % length < size))), mass_ng * size / length))
    return out

def redigest(fragments, enzymes):
    out = []
    for f in fragments:
        cuts = sorted(set([0.0, f.length] + (list(f.sites_a) if 'A' in enzymes else []) + (list(f.sites_b) if 'B' in enzymes else [])))
        for lo, hi in zip(cuts, cuts[1:]):
            out.append(Fragment(hi - lo, tuple((v - lo for v in f.sites_a if lo < v < hi)), tuple((v - lo for v in f.sites_b if lo < v < hi)), f.mass_ng * (hi - lo) / f.length))
    return out

def partial_redigest(fragments, enzyme, cut_probability=0.5):
    """Independent-site cleavage approximation, ensemble mass conserved exactly."""
    import itertools
    out = []
    for f in fragments:
        sites = f.sites_a if enzyme == 'A' else f.sites_b
        for mask in itertools.product([0, 1], repeat=len(sites)):
            probability = cut_probability ** sum(mask) * (1 - cut_probability) ** (len(sites) - sum(mask))
            cuts = [0.0] + [x for x, cut in zip(sites, mask) if cut] + [f.length]
            for lo, hi in zip(cuts, cuts[1:]):
                out.append(Fragment(hi - lo, tuple((x - lo for x in f.sites_a if lo < x < hi)), tuple((x - lo for x in f.sites_b if lo < x < hi)), f.mass_ng * probability * (hi - lo) / f.length))
    return out

def canonical(length, a, b):
    return min(((tuple(sorted((s * (x - o) % length for x in a))), tuple(sorted((s * (x - o) % length for x in b)))) for o in a for s in (-1, 1)))

def spectrum(fragments):
    bands = {}
    for f in fragments:
        bands[round(f.length, 8)] = bands.get(round(f.length, 8), 0.0) + f.mass_ng
    return tuple(((k, round(v, 6)) for k, v in sorted(bands.items())))

def resolved_groups(fragments, distance, resolution_mm=0.2):
    """Finite-width imager peaks; adjacent unresolved species share one centroid."""
    groups = []
    for length, mass in spectrum(fragments):
        if groups and abs(distance(length) - distance(groups[-1][-1][0])) < resolution_mm:
            groups[-1].append((length, mass))
        else:
            groups.append([(length, mass)])
    return groups

def resolved_spectrum(fragments, distance):
    return tuple(((float(np.exp(sum((m * np.log(g) for g, m in group)) / sum((m for g, m in group)))), sum((m for g, m in group))) for group in resolved_groups(fragments, distance)))

class RestrictionModel:
    """Random interval structures, not a tiny catalogue of renamed examples."""

    def __init__(self, seed, difficulty):
        if difficulty not in ('L1', 'L2', 'L3', 'L4'):
            raise ValueError('expected one of L1, L2, L3, L4')
        for attempt in range(201):
            if self._sample(seed, difficulty, attempt):
                self.generation_attempt = attempt
                return
        raise ValueError('no identifiable map with the required scientific structure')

    def _sample(self, seed, difficulty, _attempt):
        r = np.random.default_rng(np.random.SeedSequence([seed, 82201, _attempt]))
        self.scale_bp = float(r.integers(90, 151))
        self.length_units = 96
        gaps = r.multinomial(60, [1 / 6] * 6) + 6
        positions = np.r_[0, np.cumsum(gaps)[:-1]]
        labels = r.permutation([0, 0, 0, 1, 1, 1])
        self.a = tuple((int(x) for x, t in zip(positions, labels) if t == 0))
        self.b = tuple((int(x) for x, t in zip(positions, labels) if t == 1))
        if difficulty in ('L3', 'L4'):
            h = np.random.default_rng(np.random.SeedSequence([seed, 82203, _attempt]))
            repeated = int(h.integers(17, 25))
            third = int(h.integers(17, 28))
            last = 96 - 2 * repeated - third
            a_gaps = h.permutation([repeated, repeated, third, last])
            self.a = tuple((int(x) for x in np.r_[0, np.cumsum(a_gaps)[:-1]]))
            allowed = [x for x in range(4, 93) if all((min(abs(x - a), 96 - abs(x - a)) >= 4 for a in self.a))]
            while True:
                b = sorted((int(x) for x in h.choice(allowed, 4, replace=False)))
                if min(np.diff(b + [b[0] + 96])) >= 5:
                    break
            self.b = tuple(b)
        shift = int(r.integers(96))
        sign = int(r.choice([-1, 1]))
        self.a = tuple(sorted(((sign * x + shift) % 96 for x in self.a)))
        self.b = tuple(sorted(((sign * x + shift) % 96 for x in self.b)))
        self.offset_mm = float(r.uniform(82, 88))
        self.slope_mm = float(r.uniform(17, 20))
        # L1 is the pure-parent baseline. L3 must contradict that structural
        # family after display quantization and arbitrary calibration/site refits.
        # The same admission rule and RNG are used for both paired levels.
        if difficulty in ('L1', 'L2'):
            if any(len(group) != 1 or len([f for f in self.digest(enzyme)
                    if round(f.length, 8) in {g for g, mass in group}]) != 1
                   for enzyme in ('A', 'B')
                   for group in resolved_groups(self.digest(enzyme), self.distance)):
                return False
        elif not any(c['certificate']['admission_satisfied']
                     for c in self.baseline_certificates()):
            return False
        from .restriction_inverse import reconstruct
        sizes = [[int(round(f.length / self.scale_bp)) for f in self.digest(e)] for e in ['A', 'B', 'AB']]
        candidates = reconstruct(96, *sizes)

        def full_signature(candidate):
            signature = []
            for enzyme, other in [('A', 'B'), ('B', 'A')]:
                fs = circular_digest(96, *candidate, enzyme)
                for length in sorted({f.length for f in fs}):
                    peaks = resolved_spectrum(partial_redigest([f for f in fs if f.length == length], other), lambda x: self.distance(x * self.scale_bp))
                    signature.append((enzyme, length, tuple(((round(self.distance(g * self.scale_bp), 1), round(m, 1)) for g, m in peaks))))
            return tuple(signature)
        target = full_signature(canonical(96, self.a, self.b))
        identifiable = sum((full_signature(c) == target for c in candidates)) == 1
        return len(candidates) >= 2 and identifiable

    def baseline_certificates(self):
        """All resolvable complete-redigest developer witnesses, not lab output."""
        from .restriction_baseline import LADDER_BP, pure_parent_certificate
        ladder = [round(self.distance(bp), 1) for bp in LADDER_BP]
        rows = []
        for enzyme, other in (('A', 'B'), ('B', 'A')):
            fragments = self.digest(enzyme)
            for group in resolved_groups(fragments, self.distance):
                lengths = {length for length, mass in group}
                parents = [f for f in fragments if round(f.length, 8) in lengths]
                # Require a single physical length for the parent witness. This
                # makes the pure-parent comparison conservative and transparent.
                if len(lengths) != 1:
                    continue
                length = next(iter(lengths))
                children = resolved_spectrum(redigest(parents, other), self.distance)
                parent_distance = round(self.distance(length), 1)
                daughter_distances = [round(self.distance(g), 1) for g, mass in children]
                rows.append(dict(enzyme=enzyme, other=other, parent_length_bp=length,
                                 parent_distance_mm=parent_distance,
                                 daughter_distances_mm=daughter_distances,
                                 certificate=pure_parent_certificate(ladder, parent_distance,
                                                                     daughter_distances)))
        return rows

    def digest(self, enzymes, mass_ng=500.0):
        return circular_digest(self.length_units * self.scale_bp, [x * self.scale_bp for x in self.a], [x * self.scale_bp for x in self.b], enzymes, mass_ng)

    def distance(self, length_bp):
        return self.offset_mm - self.slope_mm * np.log10(length_bp / 100.0)

    def truth(self):
        a, b = canonical(self.length_units, self.a, self.b)
        return dict(length_bp=self.length_units * self.scale_bp, sites_a_bp=[x * self.scale_bp for x in a], sites_b_bp=[x * self.scale_bp for x in b])
