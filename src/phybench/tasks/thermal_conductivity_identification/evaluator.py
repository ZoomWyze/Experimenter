"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific conductivity checks and received evidence outcomes."""
import math
from phybench.core.outcomes import check
EVALUATOR_VERSION = 'thermal_conductivity_identification-result-only-v5.1-required-review-v1'
PARAMS = {'uniform': {'kappa': 0.05}, 'composite': {'kappa_1': 0.05, 'kappa_2': 0.05}, 'temperature_dependent': {'kappa': 0.05, 'alpha': 0.002}}
TOLERANCES = {'power_W': 0.05, 'temperature_C': 0.05}

def finite(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return False
    try:
        return math.isfinite(x)
    except OverflowError:
        return False

def submission_problem(lab, a):
    if not isinstance(a, dict):
        return 'no conduction model submitted'
    if a.get('model_class') not in PARAMS:
        return 'model_class must be uniform, composite or temperature_dependent'
    for k in ('kappa', 'kappa_1', 'kappa_2', 'alpha'):
        if k in PARAMS[a['model_class']] or a.get(k) is not None:
            v = a.get(k)
            if not finite(v) or not (0 <= v <= 0.03 if k == 'alpha' else 20 <= v <= 500):
                return 'parameters must be finite within the public search envelope'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    t = lab.truth()
    checks = [check('model_class', answer['model_class'] == t['model_class'])]
    errors = {}
    for key, limit in PARAMS[t['model_class']].items():
        value = answer.get(key)
        error = abs(value - t[key]) if finite(value) else math.inf
        error = error if key == 'alpha' else error / abs(t[key])
        errors[key] = error
        checks.append(check('accuracy_' + key, error <= limit + 1e-10))
    scientific = result_only.result(lab, answer, checks=checks, errors=errors)
    output = scientific

    from phybench.core.evaluator_freeze import normalize
    return normalize(output)


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'temperature_c': (0.2, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for power in np.r_[np.linspace(5, 15, 11), np.round(r.uniform(5, 15, 12), 1)]:
        for position in (0, 50, 100, 150, 200):
            yield dict(power_w=float(power), position_mm=position)

def response_truth(lab, q):
    m = lab._model
    from phybench.tasks.thermal_conductivity_identification.model import profile
    return dict(temperature_c=profile(q['power_w'], m.model_class, m.kappa, m.kappa_1, m.kappa_2, m.alpha)[int(q['position_mm'] // 50)])

REFERENCE_ADDITIONAL = False
