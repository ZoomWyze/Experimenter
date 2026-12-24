"""Explicit mother-liquid inventory arithmetic, without samples or equilibrium fits."""
from phybench.robot_free.measured_lab import number


def liquid_split(volume_ml, salt_mmol):
    volume = number(volume_ml, .001, 40., 'volume_ml')
    salt = number(salt_mmol, 0., 300., 'salt_mmol')
    entrained = min(.1, .02 * volume)
    fraction = entrained / volume
    return dict(supernatant_volume_ml=volume-entrained,
                supernatant_salt_mmol=salt*(1-fraction),
                pellet_liquid_volume_ml=entrained,
                pellet_liquid_salt_mmol=salt*fraction,
                source='supplied candidate liquid inventory and disclosed entrainment rule; not measurements or protein separation predictions')
