"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific truth and received history evidence acceptance."""
from phybench.core import outcomes

def submission_problem(answer):
    if not isinstance(answer, dict):
        return 'no scientific answer submitted'
    for key in ('up_fields', 'down_fields'):
        values = answer.get(key)
        if not isinstance(values, list) or len(values) != 4:
            return key + ' must contain four finite JSON numbers'
        if any((outcomes.require_numbers({'v': v}, ('v',)) for v in values)):
            return key + ' must contain four finite JSON numbers'
    problem = outcomes.require_numbers(answer, ('component_t', 'tau_s'))
    if problem:
        return problem
    if answer.get('response_family') not in ('rate_independent', 'relaxing'):
        return 'unknown response_family'
    units = {'field': 'A/m', 'flux_density': 'T'}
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
        for key in ('up_fields', 'down_fields'):
            errors[key] = max((abs(a - b) for a, b in zip(answer[key], truth[key]))) / 55
        errors['component_t'] = abs(answer['component_t'] - truth['component_t']) / (0.02 * truth['component_t'])
        errors['tau_s'] = abs(answer['tau_s'] - truth['tau_s']) / (0.1 * truth['tau_s']) if truth['tau_s'] else 0.0 if answer['tau_s'] == 0 else 2.0
        for key, error in errors.items():
            science.append(outcomes.check('accuracy_' + key, error <= 1 + 1e-10, 'independent published parameter tolerance'))
        physical = all((v > 0 for v in answer['up_fields'])) and all((v < 0 for v in answer['down_fields'])) and all((a < b for a, b in zip(answer['up_fields'], answer['up_fields'][1:]))) and (answer['component_t'] > 0) and (answer['tau_s'] >= 0)
        science.append(outcomes.check('response_family', physical and answer['response_family'] == truth['response_family'] and (answer['tau_s'] == 0 if answer['response_family'] == 'rate_independent' else answer['tau_s'] > 0)))

    result = result_only.result(lab, answer, checks=science, errors=errors, diagnostics=diagnostics, problem=problem, verification_domain='four-relay effective magnetic response and received history/prospective evidence')
    from phybench.core.evaluator_freeze import normalize
    return normalize(result)
EVALUATOR_VERSION = 'hysteresis_memory_identification-result-only-v5.1-required-review-v1'


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'flux_density_t': (0.001, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for target in (-1800, -1000, -500, 0, 500, 1000, 1800):
        for d in (0.5, 1.5, 3.0):
            yield dict(history=[[target, d], [target, 2.0]])
    for _ in range(28):
        values = r.integers(-1800, 1801, int(r.integers(1, 5)))
        yield dict(history=[[float(v), float(r.uniform(0.5, 3))] for v in values])

def response_truth(lab, q):
    m = lab._model
    model = copy.deepcopy(m)
    model.h = -1800.0
    model.time = 0.0
    model.states = -np.ones(4)
    model.polarization = -float(sum(model.weights))
    for (field, duration) in q['history']:
        value = model.advance(field, duration)
    return dict(flux_density_t=value[1])

REFERENCE_ADDITIONAL = False
