"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific and evidence booleans for both observation tracks."""
from phybench.core import outcomes
import math
EVALUATOR_VERSION = 'double_slit_geometry_identification-result-only-v5.1-required-review-v1'
SCORE_WEIGHTS = {}
PARAMETERS = {'separation_mm': 'slit_separation_mm', 'width_mm': 'slit_width_mm'}
LIMITS = {'separation_mm': 0.04, 'width_mm': 0.06}

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no answer submitted'
    problem = outcomes.require_numbers(answer, PARAMETERS)
    if problem:
        return problem
    orders = answer.get('missing_orders')
    if not isinstance(orders, list) or any((type(v) is not int or not 1 <= abs(v) <= 12 for v in orders)) or len(set(orders)) != len(orders):
        return 'missing_orders must be distinct signed integer orders with 1<=abs(m)<=12'
    return None

def evaluate_scalar_results(lab, answer):
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    errors = {key: abs(answer[key] - truth[target]) / truth[target] for key, target in PARAMETERS.items()}
    checks = [outcomes.check(key + '_correct', errors[key] <= LIMITS[key] + 1e-12) for key in PARAMETERS]
    checks.append(outcomes.check('missing_orders_correct', sorted(answer['missing_orders']) == sorted(truth['missing_orders'])))
    result = result_only.result(lab, answer, checks=checks, errors=errors)
    return result


def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    if not isinstance(answer, dict) or result_only.scoring.finite(answer.get('phase_offset_rad')) is False or isinstance(answer.get('phase_offset_rad'), bool) or not isinstance(answer.get('phase_offset_rad'), (int,float)):
        return result_only.result(lab, answer, problem='required finite scientific parameter: phase_offset_rad')
    base = evaluate_scalar_results(lab, answer)
    if not base["valid"]: return base
    checks = [c for c in base["outcome"]["checks"] if c["id"] != "request_budget"]
    delta = abs(math.remainder(answer['phase_offset_rad']-lab.truth()['phase_offset_rad'], math.pi))
    checks.append(outcomes.check('phase_offset_rad',delta <= 0.06+1e-12, "periodic distance modulo pi <= 0.06 rad"))
    return result_only.result(lab, answer, checks=checks, errors={**base["outcome"]["errors"],'phase_offset_rad':delta})


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'intensity': (0.003, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for wavelength in (500, 600, 650):
        for distance in (0.9, 1.3):
            for y in np.linspace(-8, 8, 81):
                yield dict(y_mm=float(y), wavelength_nm=wavelength, distance_m=distance)
    for _ in range(36):
        yield dict(y_mm=float(r.integers(-40, 41) / 5), wavelength_nm=int(r.choice([500, 600, 650])), distance_m=float(r.choice([0.9, 1.0, 1.1, 1.2, 1.3])))

def response_truth(lab, q):
    m = lab._model
    return dict(intensity=m.intensity(q['y_mm'], q['wavelength_nm'], q['distance_m'], m.slit_separation_mm, m.slit_width_mm, m.phase_offset_rad))

REFERENCE_ADDITIONAL = False
