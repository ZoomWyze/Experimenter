"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific correctness and acquired-evidence sufficiency."""
from phybench.core import outcomes
from .contract import FIELDS
EVALUATOR_VERSION = 'enzyme_inhibition_identification-result-only-v5.1-required-review-v1'
LIMITS = {'vmax': 0.08, 'km': 0.1, 'ki': 0.12, 'ks': 0.12, 'rho': 0.05}

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no answer submitted'
    problem = outcomes.require_numbers(answer, FIELDS)
    if problem:
        return problem
    if answer.get('model_class') not in ('competitive', 'partial_competitive'):
        return 'model_class must name a declared response family'
    if any(answer[k] <= 0 for k in ('vmax', 'km', 'ki', 'ks')) or not 0 <= answer['rho'] <= 1:
        return 'vmax, km, ki and ks must be positive; rho must be within 0..1'
    if (answer['model_class'] == 'competitive') != (answer['rho'] == 0):
        return 'competitive requires rho=0; partial_competitive requires positive rho'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):return evaluate_response(lab,answer)
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    checks = [outcomes.check('macroscopic_class_correct', answer['model_class'] == truth['model_class'])]
    errors = {}
    for key, limit in LIMITS.items():
        errors[key] = abs(answer[key] - truth[key]) if key == 'rho' else abs(answer[key] - truth[key]) / truth[key]
        checks.append(outcomes.check(key + '_correct', answer[key] == 0 if key == 'rho' and truth['rho'] == 0 else errors[key] <= limit + 1e-12))
    result = result_only.result(lab, answer, checks=checks, errors=errors)
    return result


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'absorbance': (0.0003, 0.001)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    for _ in range(56):
        yield dict(substrate_mm=float(r.uniform(0.1, 6)), inhibitor_mm=float(r.uniform(0, 1.5)), time_s=float(round(r.uniform(5, 120), 1)))
    yield dict(substrate_mm=1.0, inhibitor_mm=0.0, time_s=0.0)

def response_truth(lab, q):
    m = lab._model
    return dict(absorbance=m.absorbance(q['substrate_mm'], q['inhibitor_mm'], q['time_s']))

REFERENCE_ADDITIONAL = True
