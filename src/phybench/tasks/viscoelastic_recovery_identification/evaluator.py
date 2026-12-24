"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific result and actually received hereditary-response evidence."""
import math
from phybench.core.outcomes import check
from phybench.core.evaluator_freeze import normalize
from .inference import KEYS, LIMITS, ACTIVE, BOUNDS
EVALUATOR_VERSION = 'viscoelastic_recovery_identification-result-only-v5.1-required-review-v1'
PARAMETER_TOLERANCES = LIMITS
TOLERANCES = {'force': 0.0005, 'time': 0.005, 'extension': 5e-05}

def finite(v):
    return isinstance(v, (int, float)) and (not isinstance(v, bool)) and result_only.scoring.finite(v)

def submission_problem(lab, a):
    if not isinstance(a, dict):
        return 'no recovery result submitted'
    if a.get('response_family') not in ACTIVE:
        return 'provide a supported response_family'
    for k in KEYS:
        v = a.get(k)
        if not finite(v) or not (BOUNDS[k][0] <= v <= BOUNDS[k][1] if k in ACTIVE[a['response_family']] else 0 <= v <= BOUNDS[k][1]):
            return 'provide finite parameters within public active ranges and zero absent terms'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    t = lab.truth()
    checks = [check('model_family', answer['response_family'] == t['response_family'])]
    errors = {}
    for k, tol in LIMITS.items():
        err = abs(answer[k] - t[k])
        errors[k] = err
        checks.append(check('accuracy_' + k, answer[k] == 0 if t[k] == 0 else err <= tol + 1e-10))
    scientific = result_only.result(lab, answer, checks=checks, errors=errors)
    r = scientific

    return normalize(r)
from .inference import same_history


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'extension_mm': (0.0003, 0.002)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for force in (0.1, 0.3, 0.6):
        for duration in (0.1, 2.0, 20.0, 120.0):
            yield dict(history=[[force, duration], [0.0, min(duration, 60.0)]])
    for _ in range(30):
        yield dict(history=[[float(round(r.uniform(0, 0.6), 3)), float(r.uniform(0.1, 50))] for j in range(int(r.integers(1, 5)))])

def response_truth(lab, q):
    m = lab._model
    model = copy.deepcopy(m)
    model.reset()
    for (force, duration) in q['history']:
        model.set_stress(force / 10)
        model.advance(duration)
    return dict(extension_mm=model.displacement)

REFERENCE_ADDITIONAL = False
