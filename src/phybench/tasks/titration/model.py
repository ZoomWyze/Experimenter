"""Hidden deterministic acid-base chemistry shared by every titration track.

The public experiment is a potentiometric titration of an unknown acid aliquot
with standardized sodium hydroxide.  pH is solved from the full charge balance
of the diluted solution, so buffer regions, equivalence-point pH and the shape
of both jumps of a two-proton system emerge from chemistry rather than from a
scripted curve.  Only the evaluator may read :meth:`TitrationModel.truth`.
"""
from __future__ import annotations
import math
from dataclasses import asdict, dataclass
import numpy as np
KW = 1e-14
TITRANT_CONCENTRATION_M = 0.1
ALIQUOT_ML = 25.0
DILUENT_WATER_ML = 50.0
BURETTE_CAPACITY_ML = 50.0
DROP_VOLUME_ML = 0.05
MAX_SINGLE_ADDITION_ML = 25.0
INDICATORS = ('phenolphthalein', 'methyl_orange', 'bromothymol_blue')
MODEL_FAMILIES = ('strong_monoprotic', 'weak_monoprotic', 'diprotic', 'strong_weak_mixture')
SPECIMEN_DOMAIN = {
    'monoprotic_concentration_M': (0.07,0.15), 'weak_pka': (3.9,5.4),
    'diprotic_concentration_M': (0.05,0.085), 'diprotic_pka1': (2.4,3.0), 'diprotic_pka2': (7.0,7.6),
    'mixture_strong_M': (0.032,0.05), 'mixture_ratio_low': (0.45,0.62),
    'mixture_ratio_high': (1.6,2.1), 'mixture_pka': (6.7,7.4)}

def specimen_admitted(c):
    def inside(key,value):
        return value is not None and SPECIMEN_DOMAIN[key][0] <= value <= SPECIMEN_DOMAIN[key][1]
    if c.model_family == 'strong_monoprotic':
        return inside('monoprotic_concentration_M',c.strong_acid_M) and c.weak_acid_M==c.diprotic_acid_M==0
    if c.model_family == 'weak_monoprotic':
        return inside('monoprotic_concentration_M',c.weak_acid_M) and inside('weak_pka',c.weak_pka) and c.strong_acid_M==c.diprotic_acid_M==0
    if c.model_family == 'diprotic':
        return all((inside('diprotic_concentration_M',c.diprotic_acid_M),inside('diprotic_pka1',c.diprotic_pka1),inside('diprotic_pka2',c.diprotic_pka2))) and c.strong_acid_M==c.weak_acid_M==0
    if c.model_family == 'strong_weak_mixture' and inside('mixture_strong_M',c.strong_acid_M):
        ratio=c.weak_acid_M/c.strong_acid_M
        return (inside('mixture_ratio_low',ratio) or inside('mixture_ratio_high',ratio)) and inside('mixture_pka',c.weak_pka) and c.diprotic_acid_M==0
    return False

def normalize_difficulty(value: str | None) -> str:
    difficulty = str(value or 'L1').strip().upper()
    if difficulty not in {'L1', 'L2', 'L3', 'L4'}:
        raise ValueError(f'unknown titration difficulty: {difficulty}')
    return difficulty

@dataclass(frozen=True)
class AcidComposition:
    """Formal analyte concentrations in the pipetted aliquot."""
    model_family: str
    strong_acid_M: float = 0.0
    weak_acid_M: float = 0.0
    weak_pka: float | None = None
    diprotic_acid_M: float = 0.0
    diprotic_pka1: float | None = None
    diprotic_pka2: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)

def _anion_charge(h: float, composition: AcidComposition, dilution: float) -> float:
    """Total negative charge carried by acid conjugate bases at [H+] = h."""
    charge = composition.strong_acid_M * dilution
    if composition.weak_acid_M > 0 and composition.weak_pka is not None:
        ka = 10.0 ** (-composition.weak_pka)
        charge += composition.weak_acid_M * dilution * ka / (h + ka)
    if composition.diprotic_acid_M > 0:
        ka1 = 10.0 ** (-float(composition.diprotic_pka1))
        ka2 = 10.0 ** (-float(composition.diprotic_pka2))
        denominator = h * h + ka1 * h + ka1 * ka2
        alpha1 = ka1 * h / denominator
        alpha2 = ka1 * ka2 / denominator
        charge += composition.diprotic_acid_M * dilution * (alpha1 + 2.0 * alpha2)
    return charge

def solution_ph(composition: AcidComposition, titrant_ml: float, *, aliquot_ml: float=ALIQUOT_ML, water_ml: float=DILUENT_WATER_ML, titrant_M: float=TITRANT_CONCENTRATION_M) -> float:
    """Solve the charge balance for one mixed solution.

    ``[H+] + [Na+] = [OH-] + sum(conjugate-base charge)`` is monotonic in
    log[H+], so a bracketed bisection is robust over the full 0-14 range.
    """
    titrant_ml = max(0.0, float(titrant_ml))
    total_ml = aliquot_ml + water_ml + titrant_ml
    dilution = aliquot_ml / total_ml
    sodium = titrant_M * titrant_ml / total_ml

    def balance(log_h: float) -> float:
        h = 10.0 ** log_h
        return h + sodium - KW / h - _anion_charge(h, composition, dilution)
    low, high = (-15.0, 1.0)
    for _ in range(80):
        middle = 0.5 * (low + high)
        if balance(middle) > 0.0:
            high = middle
        else:
            low = middle
    return float(-0.5 * (low + high))

def equivalence_volumes_ml(composition: AcidComposition, *, aliquot_ml: float=ALIQUOT_ML, titrant_M: float=TITRANT_CONCENTRATION_M) -> list[float]:
    """Stoichiometric titrant volumes for every resolvable equivalence point."""
    scale = aliquot_ml / titrant_M
    family = composition.model_family
    if family == 'strong_monoprotic':
        return [composition.strong_acid_M * scale]
    if family == 'weak_monoprotic':
        return [composition.weak_acid_M * scale]
    if family == 'diprotic':
        first = composition.diprotic_acid_M * scale
        return [first, 2.0 * first]
    if family == 'strong_weak_mixture':
        first = composition.strong_acid_M * scale
        return [first, first + composition.weak_acid_M * scale]
    raise ValueError(f'unknown acid model family: {family}')

def _sigmoid(value: float) -> float:
    return 1.0 / (1.0 + math.exp(-value))

def _mix(a, b, t: float) -> tuple[float, float, float]:
    return tuple((float(x + (y - x) * t) for x, y in zip(a, b)))

def indicator_color(indicator: str | None, ph: float) -> dict:
    """Return the physical indicator tint used by every renderer.

    ``rgb`` is the transmitted colour of the solution and ``strength`` is the
    visual saturation (0 means water-clear).  ``name`` is a coarse human colour
    word; the CLI track may expose it, the visual track must not.
    """
    ph = float(ph)
    clear = (0.93, 0.96, 0.98)
    if not indicator:
        return {'rgb': clear, 'strength': 0.0, 'name': 'colorless'}
    if indicator == 'phenolphthalein':
        t = _sigmoid((ph - 9.05) / 0.32)
        rgb = _mix(clear, (0.86, 0.07, 0.52), t)
        if t < 0.08:
            name = 'colorless'
        elif t < 0.35:
            name = 'faint pink'
        elif t < 0.75:
            name = 'pink'
        else:
            name = 'magenta'
        return {'rgb': rgb, 'strength': float(0.9 * t), 'name': name}
    if indicator == 'methyl_orange':
        t = _sigmoid((ph - 3.75) / 0.28)
        rgb = _mix((0.84, 0.11, 0.09), (0.99, 0.7, 0.08), t)
        name = 'red' if t < 0.25 else 'orange' if t < 0.75 else 'yellow'
        return {'rgb': rgb, 'strength': 0.82, 'name': name}
    if indicator == 'bromothymol_blue':
        t = _sigmoid((ph - 7.0) / 0.34)
        yellow, green, blue = ((0.95, 0.83, 0.12), (0.22, 0.66, 0.34), (0.09, 0.3, 0.82))
        rgb = _mix(yellow, green, t / 0.5) if t < 0.5 else _mix(green, blue, (t - 0.5) / 0.5)
        name = 'yellow' if t < 0.3 else 'green' if t < 0.7 else 'blue'
        return {'rgb': rgb, 'strength': 0.8, 'name': name}
    raise ValueError(f'unknown indicator: {indicator}')

class TitrationModel:
    """One seeded unknown-acid episode."""

    def __init__(self, *, seed: int, difficulty: str | None=None):
        self.seed = int(seed)
        self.difficulty = normalize_difficulty(difficulty)
        science_level = 1 if self.difficulty in {'L1', 'L2'} else 3
        rng = np.random.default_rng(np.random.SeedSequence([self.seed, 51407, science_level]))
        variant = np.random.default_rng(self.seed + 103).integers(3)
        if self.difficulty in {'L1', 'L2'}:
            self.composition = AcidComposition(model_family='strong_monoprotic', strong_acid_M=float(rng.uniform(*SPECIMEN_DOMAIN['monoprotic_concentration_M'])))
        elif variant == 2:
            self.composition = AcidComposition(model_family='weak_monoprotic', weak_acid_M=float(rng.uniform(*SPECIMEN_DOMAIN['monoprotic_concentration_M'])), weak_pka=float(rng.uniform(*SPECIMEN_DOMAIN['weak_pka'])))
        elif variant == 0:
            self.composition = AcidComposition(model_family='diprotic', diprotic_acid_M=float(rng.uniform(*SPECIMEN_DOMAIN['diprotic_concentration_M'])), diprotic_pka1=float(rng.uniform(*SPECIMEN_DOMAIN['diprotic_pka1'])), diprotic_pka2=float(rng.uniform(*SPECIMEN_DOMAIN['diprotic_pka2'])))
        else:
            strong = float(rng.uniform(*SPECIMEN_DOMAIN['mixture_strong_M']))
            ratio = float(rng.choice([rng.uniform(*SPECIMEN_DOMAIN['mixture_ratio_low']), rng.uniform(*SPECIMEN_DOMAIN['mixture_ratio_high'])]))
            self.composition = AcidComposition(model_family='strong_weak_mixture', strong_acid_M=strong, weak_acid_M=strong * ratio, weak_pka=float(rng.uniform(*SPECIMEN_DOMAIN['mixture_pka'])))
        self._delivery_bias = float(0.0)
        if not specimen_admitted(self.composition):
            raise ValueError('Generated specimen is outside the enrollment domain')

    def ph(self, titrant_ml: float) -> float:
        return solution_ph(self.composition, titrant_ml)

    def delivered_volume(self, requested_ml: float, *, sample_id: int, addition: int) -> float:
        """Real stopcock delivery differs slightly from the requested volume."""
        rng = np.random.default_rng(self.seed * 1009 + sample_id * 7919 + addition * 131 + 17)
        actual = float(requested_ml) * (1.0 + self._delivery_bias + 0.0)
        actual += 0.0
        return max(0.0, actual)

    def initial_burette_reading(self, sample_id: int) -> float:
        rng = np.random.default_rng(self.seed * 313 + sample_id * 29 + 5)
        return float(round(rng.uniform(0.1, 1.2), 2))

    def ph_meter_reading(self, true_ph: float, *, sample_id: int, reading: int) -> float:
        rng = np.random.default_rng(self.seed * 7717 + sample_id * 97 + reading * 13 + 3)
        return float(round(true_ph + 0.0, 2))

    def acceptable_indicators(self) -> tuple[str, ...]:
        if self.composition.model_family == 'strong_monoprotic':
            return ('bromothymol_blue', 'phenolphthalein')
        return ('phenolphthalein',)

    def truth(self) -> dict:
        composition = self.composition
        family = composition.model_family
        volumes = equivalence_volumes_ml(composition)
        if family == 'strong_monoprotic':
            primary, secondary, pkas = (composition.strong_acid_M, None, [])
        elif family == 'weak_monoprotic':
            primary, secondary, pkas = (composition.weak_acid_M, None, [composition.weak_pka])
        elif family == 'diprotic':
            primary, secondary = (composition.diprotic_acid_M, None)
            pkas = [composition.diprotic_pka1, composition.diprotic_pka2]
        else:
            primary, secondary = (composition.strong_acid_M, composition.weak_acid_M)
            pkas = [composition.weak_pka]
        return {'model_family': family, 'acid_concentration_M': float(primary), 'second_component_concentration_M': None if secondary is None else float(secondary), 'pka_values': [float(value) for value in pkas], 'equivalence_volumes_ml': [float(value) for value in volumes], 'equivalence_ph': [self.ph(value) for value in volumes], 'acceptable_indicators': list(self.acceptable_indicators()), 'titrant_concentration_M': TITRANT_CONCENTRATION_M, 'aliquot_ml': ALIQUOT_ML, 'composition': composition.to_dict()}
__all__ = ['ALIQUOT_ML', 'AcidComposition', 'BURETTE_CAPACITY_ML', 'DILUENT_WATER_ML', 'DROP_VOLUME_ML', 'INDICATORS', 'MAX_SINGLE_ADDITION_ML', 'MODEL_FAMILIES', 'TITRANT_CONCENTRATION_M', 'TitrationModel', 'equivalence_volumes_ml', 'indicator_color', 'normalize_difficulty', 'solution_ph']
