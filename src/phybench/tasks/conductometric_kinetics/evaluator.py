"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific results and acquired evidence, without weighted scores."""
from phybench.core import outcomes
from .contract import FIELDS, TOLERANCES
EVALUATOR_VERSION = 'conductometric_kinetics-result-only-v5.3-expression-interface-v2'
SCORE_WEIGHTS = {}

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no answer was submitted'
    problem = outcomes.require_numbers(answer, FIELDS)
    if problem:
        return problem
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
    for key, tol, relative in zip(FIELDS, TOLERANCES, (True, True, False)):
        error = abs(answer[key] - truth[key]) / (abs(truth[key]) if relative else 1.0)
        errors[key] = error
        checks.append(outcomes.check(key + '_correct', error <= tol + 1e-12))
    scientific = result_only.result(lab, answer, checks=checks, errors=errors)
    return scientific


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'conductivity_ms_cm': (0.02, 0.001)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for (ester, base, temp) in ((10, 40, 20), (40, 10, 40), (25, 25, 25)):
        for t in (0, 30, 120, 300, 600):
            yield dict(time_s=t, ester_ml=ester, base_ml=base, temperature_c=temp)
    for _ in range(36):
        yield dict(time_s=int(r.integers(601)), ester_ml=float(r.uniform(10, 40)), base_ml=float(r.uniform(10, 40)), temperature_c=float(round(r.uniform(20, 40), 1)))

def response_truth(lab, q):
    m = lab._model
    return dict(conductivity_ms_cm=m.value(q['time_s'], q['ester_ml'], q['base_ml'], q['temperature_c']))

REFERENCE_ADDITIONAL = False
