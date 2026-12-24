"""Developer certificate against every pure-parent complete-digest model.

No site-count assumption, nominal map or hidden calibration is used here.
The public 0.1-mm readout defines closed half-division intervals. Ladder
differences bound every shared positive migration slope; the intercept cancels
in daughter/parent length ratios. A pure linear parent must have a sum of
distinct daughter lengths no greater than its own length. The same inequality
holds for unresolved daughter centroids: choose at least one fragment at or
above each geometric centroid. This is a conservative family exclusion, not
an agent evidence gate or a finite-start best-fit claim.
"""
import math

LADDER_BP = (500, 1000, 2000, 4000, 8000, 16000)
DISTANCE_DIVISION_MM = 0.1
ADMISSION_MARGIN = 0.05


def slope_interval(ladder_distances):
    if len(ladder_distances) != len(LADDER_BP):
        raise ValueError('six ladder distances required')
    low, high = 0., math.inf
    for i, left in enumerate(LADDER_BP):
        for j in range(i + 1, len(LADDER_BP)):
            denominator = math.log10(LADDER_BP[j] / left)
            difference = ladder_distances[i] - ladder_distances[j]
            low = max(low, (difference - DISTANCE_DIVISION_MM) / denominator)
            high = min(high, (difference + DISTANCE_DIVISION_MM) / denominator)
    if not 0 < low <= high + 1e-10:
        raise ValueError('ladder incompatible with a positive shared log calibration')
    return low, high


def pure_parent_certificate(ladder_distances, parent_distance, daughter_distances):
    """Lower bound valid for all calibration/readout errors allowed publicly.

    Each true difference lies within displayed difference +/-0.1 mm. Minimize
    each length ratio over the whole slope interval independently; this is a
    superset of a joint calibration refit, so a violation excludes that refit
    and every legal parent cut-site pattern as well. The extra 0.05 admission
    margin is an environment robustness choice, not the scientific threshold.
    """
    low, high = slope_interval(ladder_distances)
    bounds = []
    for distance in daughter_distances:
        difference = parent_distance - distance - DISTANCE_DIVISION_MM
        slope = low if difference <= 0 else high
        bounds.append(10 ** (difference / slope))
    total = math.fsum(bounds)
    return dict(slope_interval_mm=[low, high],
                daughter_ratio_lower_bounds=bounds, ratio_sum_lower_bound=total,
                pure_parent_upper_bound=1., exclusion_margin=total - 1.,
                excluded=total > 1. + 1e-10,
                admission_satisfied=total >= 1. + ADMISSION_MARGIN)
