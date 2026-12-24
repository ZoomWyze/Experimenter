"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific truth and received observational evidence booleans."""
from phybench.core import outcomes
from .physics import FAMILIES
from .inference import KEYS
LIMITS = dict(zip(KEYS, (0.08, 0.08, 0.08, 0.08, 0.003, 0.015, 0.08, 0.08)))
ABSOLUTE = ('contact_mix', 'offset_mv')
TOLERANCES = {k: 0.0005 for k in ('field_t', 'current_ma', 'longitudinal_mv', 'transverse_mv')}

def submission_problem(answer):
    if not isinstance(answer, dict):
        return 'no scientific answer submitted'
    problem = outcomes.require_numbers(answer, KEYS)
    if problem:
        return problem
    if answer.get('carrier_family') not in FAMILIES:
        return 'carrier_family must name a declared response family'
    units = dict(field_t='T', current_ma='mA', longitudinal_mv='mV', transverse_mv='mV')
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    problem = submission_problem(answer)
    science = []
    evidence = []
    errors = {}
    diagnostics = {}
    if not problem:
        truth = lab.truth()
        for key, limit in LIMITS.items():
            delta = abs(answer[key] - truth[key])
            if key in ('density_middle', 'mobility_middle') and truth[key] == 0:
                passed = answer[key] == 0
                error = delta
            else:
                tolerance = limit if key in ABSOLUTE else abs(truth[key]) * limit
                error = delta / tolerance
                passed = error <= 1 + 1e-10
            errors[key] = error
            science.append(outcomes.check('accuracy_' + key, passed, 'independent published parameter limit'))
        ordered = answer['mobility_fast'] > answer['mobility_slow'] > 0 and answer['density_fast'] > 0 and (answer['density_slow'] > 0)
        if answer['carrier_family'] == 'three_channel':
            ordered = ordered and answer['mobility_fast'] > answer['mobility_middle'] > answer['mobility_slow'] and (answer['density_middle'] > 0)
        else:
            ordered = ordered and answer['density_middle'] == answer['mobility_middle'] == 0
        science.append(outcomes.check('response_family', answer['carrier_family'] == truth['carrier_family'] and ordered))
    result = result_only.result(lab, answer, checks=science, errors=errors, diagnostics=diagnostics, problem=problem, verification_domain='Drude carrier response and received cross-condition/prospective voltage evidence')
    from phybench.core.evaluator_freeze import normalize
    return normalize(result)
EVALUATOR_VERSION = 'hall_transport_identification-result-only-v5.1-required-review-v1'


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'longitudinal_mv': (0.003, 0.002), 'transverse_mv': (0.003, 0.002)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for field in np.r_[np.linspace(-2, 2, 25), r.uniform(-2, 2, 24)]:
        yield dict(field_t=float(round(field, 3)), current_ma=float(r.choice([-0.8, -0.2, 0.2, 0.8])))
    for _ in range(24):
        yield dict(field_t=float(round(r.uniform(-2, 2), 3)), current_ma=float(r.choice([-1, 1]) * round(r.uniform(0.05, 1), 3)))

def response_truth(lab, q):
    m = lab._model
    (vx, vy) = m.response(q['field_t'], q['current_ma'])
    return dict(longitudinal_mv=vx, transverse_mv=vy)

REFERENCE_ADDITIONAL = False
