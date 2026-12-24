"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific outcome and evidence booleans, without weighted scoring."""
from phybench.core import outcomes
from .contract import FIELDS
EVALUATOR_VERSION = 'damped_oscillator_identification-result-only-v5.1-required-review-v1'
SCORE_WEIGHTS = {}
PARAMETERS = {key: key for key in FIELDS}
LIMITS = {'natural_frequency_hz': 0.06, 'damping_ratio': 0.15}

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no answer submitted'
    problem = outcomes.require_numbers(answer, (*FIELDS, 'feedthrough'))
    if problem:
        return problem
    if answer.get('model_family') not in ('baseline', 'elastic_feedthrough'):
        return 'model_family must be baseline or elastic_feedthrough'
    if not 0 <= answer['feedthrough'] <= 1:
        return 'feedthrough must be within 0..1'
    if (answer['model_family'] == 'baseline') != (answer['feedthrough'] == 0):
        return 'baseline requires feedthrough=0; elastic_feedthrough requires a positive value'
    return None

def evaluate_scalar_results(lab, answer):
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    checks = [outcomes.check('damping_classification_correct', answer['model_family'] == truth['damping_regime'])]
    errors = {}
    for key in FIELDS:
        errors[key] = abs(answer[key] - truth[key]) / truth[key]
        checks.append(outcomes.check(key + '_correct', errors[key] <= LIMITS[key] + 1e-12))
    result = result_only.result(lab, answer, checks=checks, errors=errors)
    return result


def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    if not isinstance(answer, dict) or result_only.scoring.finite(answer.get('feedthrough')) is False or isinstance(answer.get('feedthrough'), bool) or not isinstance(answer.get('feedthrough'), (int,float)):
        return result_only.result(lab, answer, problem='required finite scientific parameter: feedthrough')
    base = evaluate_scalar_results(lab, answer)
    if not base["valid"]: return base
    checks = [c for c in base["outcome"]["checks"] if c["id"] != "request_budget"]
    delta = abs(answer['feedthrough']-lab.truth()['feedthrough'])
    checks.append(outcomes.check('feedthrough',answer['feedthrough'] == 0 if lab.truth()['feedthrough'] == 0 else delta <= 0.05+1e-12, "absolute error <= 0.05"))
    return result_only.result(lab, answer, checks=checks, errors={**base["outcome"]["errors"],'feedthrough':delta})


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'amplitude_mm': (0.003, 0.002), 'phase_deg': (0.3, 0), 'decay_mm': (0.003, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for f in np.r_[np.linspace(2, 5, 31), r.uniform(2, 5, 24)]:
        yield dict(frequency_hz=float(f), drive_mm=float(r.choice([0.1, 0.2, 0.3])), time_s=float(r.choice(np.arange(9) / 10)))
    for _ in range(24):
        yield dict(frequency_hz=float(r.uniform(2, 5)), drive_mm=float(round(r.uniform(0.1, 0.3), 3)), time_s=float(r.choice(np.arange(9) / 10)))

def response_truth(lab, q):
    m = lab._model
    (a, p) = m.response(q['frequency_hz'], q['drive_mm'])
    return dict(amplitude_mm=a, phase_deg=p, decay_mm=math.exp(-m.damping_ratio * 2 * math.pi * m.natural_frequency_hz * q['time_s']))

REFERENCE_ADDITIONAL = False
