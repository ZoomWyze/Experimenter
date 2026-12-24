"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific truth checks with circular coordinate registration."""
import math
from phybench.core.outcomes import check
from .inference import map_error
EVALUATOR_VERSION = 'restriction_map_identification-result-only-v4.3-public-contract-v2'

def finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no map submitted'
    L = answer.get('total_length_bp')
    if not finite(L) or not 8500 <= L <= 14600:
        return 'total_length_bp must be finite and within 8500..14600'
    arrays = []
    for key in ('sites_a_bp', 'sites_b_bp'):
        x = answer.get(key)
        if not isinstance(x, list) or len(x) not in (3, 4) or (not all((finite(v) and 0 <= v < L for v in x))) or (len(set(x)) != len(x)):
            return 'site arrays require 3 or 4 distinct finite coordinates within the circle'
        arrays.append(x)
    if set(arrays[0]) & set(arrays[1]):
        return 'recognition sites cannot be shared'
    return None

def evaluate_episode(lab, answer):
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    t = lab.truth()
    candidate = (tuple((96 * x / t['length_bp'] for x in t['sites_a_bp'])), tuple((96 * x / t['length_bp'] for x in t['sites_b_bp'])))
    error = map_error(answer['total_length_bp'], answer['sites_a_bp'], answer['sites_b_bp'], candidate)
    le = abs(answer['total_length_bp'] / t['length_bp'] - 1)
    scientific = result_only.result(lab, answer, checks=[check('total_length', le <= 0.01 + 1e-10), check('map_coordinates', error <= 0.45 + 1e-08)], errors=dict(circular_site_error_units=error, relative_length_error=le))
    output = scientific

    from phybench.core.evaluator_freeze import normalize
    return normalize(output)
