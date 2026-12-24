"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Final scientific results, including a localized observation diagnosis."""
from phybench.core import outcomes
from .contract import KEYS
EVALUATOR_VERSION = 'coupled_mode_identification-result-only-v5.1-required-review-v1'
SCORE_WEIGHTS = {}
TOLERANCES = {k: 0.0005 for k in ('x1_in_phase', 'x1_quadrature', 'x2_in_phase', 'x2_quadrature')}
PARAMETER_TOLERANCES = {k: lambda value: 0.05 * value for k in KEYS}

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no answer submitted'
    problem = outcomes.require_numbers(answer, KEYS)
    if problem:
        return problem
    if answer.get('response_family') not in ('two_visible_modes', 'coupled_attachment'):
        return 'unsupported response_family'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):return evaluate_response(lab,answer)
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    checks = [outcomes.check('response_family_correct', answer['response_family'] == truth['response_family'])]
    errors = {}
    for key in KEYS:
        target = truth[key]
        error = abs(answer[key] - target)
        if target:
            error /= target
        errors[key] = error
        checks.append(outcomes.check(key + '_correct', error <= 0.05 + 1e-12 if target else answer[key] == 0.0))
    result = result_only.result(lab, answer, checks=checks, errors=errors)
    return result


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'x1_in_phase': (0.003, 0.002), 'x1_quadrature': (0.003, 0.002), 'x2_in_phase': (0.003, 0.002), 'x2_quadrature': (0.003, 0.002)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    for _ in range(64):
        yield dict(frequency_hz=float(r.uniform(0.3, 3)), drive=int(r.integers(2)), force_n=float(r.uniform(0.0005, 0.002)), added_mass_kg=float(r.uniform(0, 0.15)))

def response_truth(lab, q):
    m = lab._model
    z = m.measure(q['frequency_hz'], q['drive'], q['force_n'], q['added_mass_kg'])
    return dict(x1_in_phase=z[0].real, x1_quadrature=z[0].imag, x2_in_phase=z[1].real, x2_quadrature=z[1].imag)

REFERENCE_ADDITIONAL = True
