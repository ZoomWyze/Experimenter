"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific correctness and acquired-evidence sufficiency."""
from phybench.core import outcomes
from .contract import FIELDS
EVALUATOR_VERSION = 'electrochemical_impedance_identification-result-only-v5.1-required-review-v1'
LIMITS = {'rs': 0.08, 'rct': 0.08, 'capacitance_uf': 0.1, 'sigma': 0.1, 'tau': 0.15}
TOLERANCES = {'frequency_hz': 5e-05, 'z_real': 0.05, 'z_imag': 0.05}

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no answer submitted'
    problem = outcomes.require_numbers(answer, FIELDS)
    if problem:
        return problem
    if answer.get('model_class') not in ('semi_infinite', 'finite_transmissive'):
        return 'model_class must name a declared response family'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):return evaluate_response(lab,answer)
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    checks = [outcomes.check('diffusion_family_correct', answer['model_class'] == truth['model_class'])]
    errors = {}
    for key, limit in LIMITS.items():
        errors[key] = abs(answer[key] - truth[key]) / truth[key] if truth[key] else abs(answer[key])
        checks.append(outcomes.check(key + '_correct', errors[key] <= limit + 1e-12 if truth[key] else answer[key] == 0))
    result = result_only.result(lab, answer, checks=checks, errors=errors)
    return result


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'real_ohm': (0.2, 0.001), 'imag_ohm': (0.2, 0.001)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    for f in np.r_[np.geomspace(0.01, 10000, 41), 10 ** r.uniform(-2, 4, 24)]:
        yield dict(frequency_hz=float(round(f, 4)))

def response_truth(lab, q):
    m = lab._model
    z = m.response(q['frequency_hz'])
    return dict(real_ohm=z.real, imag_ohm=z.imag)

REFERENCE_ADDITIONAL = True
