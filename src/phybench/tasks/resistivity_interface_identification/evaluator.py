"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific truth and received instrument evidence booleans."""
from phybench.core.outcomes import check, require_numbers
from .contract import LIMITS, TOLERANCES
from .inference import design as supported_design
EVALUATOR_VERSION = 'resistivity_interface_identification-result-only-v5.1-required-review-v1'

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no interface model submitted'
    problem = require_numbers(answer, LIMITS)
    if problem:
        return problem
    if answer.get('model_class') not in ('horizontal', 'sloping'):
        return 'model_class must be horizontal or sloping'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    checks = []
    errors = {}
    for key, limit in LIMITS.items():
        err = abs(answer[key] - truth[key])
        err = err if key in ('dip_deg', 'offset_mv') else err / abs(truth[key])
        errors[key] = err
        checks.append(check('accuracy_' + key, err <= limit + 1e-10))
    legal = 40 <= answer['rho_upper'] <= 200 and 10 <= answer['rho_lower'] <= 100 and (2 <= answer['depth_m'] <= 7) and (-18 <= answer['dip_deg'] <= 18) and (-2 <= answer['offset_mv'] <= 2)
    checks.extend([check('public_result_domain', legal), check('response_family', answer['model_class'] == truth['model_class'] and (answer['model_class'] != 'horizontal' or answer['dip_deg'] == 0.0))])
    scientific = result_only.result(lab, answer, checks=checks, errors=errors)
    output = scientific

    from phybench.core.evaluator_freeze import normalize
    return normalize(output)


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'voltage_mv': (0.0015, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    from phybench.tasks.resistivity_interface_identification.physics import ELECTRODES
    for center in range(-6, 7):
        for spacing in (2, 4, 6, 8, 10, 12):
            if all((x in ELECTRODES for x in (center - 1.5 * spacing, center - 0.5 * spacing, center + 0.5 * spacing, center + 1.5 * spacing))):
                for current in (-0.8, 0.8, float(r.choice([-1, 1]) * round(r.uniform(0.05, 1), 3))):
                    yield dict(center_m=center, spacing_m=spacing, current_ma=current)

def response_truth(lab, q):
    m = lab._model
    return dict(voltage_mv=m.response(q['center_m'], q['spacing_m'], q['current_ma']))

REFERENCE_ADDITIONAL = False
