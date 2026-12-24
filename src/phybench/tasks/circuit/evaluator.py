"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific and acquired-evidence booleans; no weighted scoring."""
from phybench.core import outcomes
from .spec import TASK
from .contract import EMF_GATE_V, RESISTANCE_GATE_REL, POLARIZATION_GATE
VERSION = TASK.metadata['version']
EVALUATOR_VERSION = 'circuit-result-only-v5.1-required-review-v1'
SCORE_WEIGHTS = {}

def submission_problem(answer):
    if not isinstance(answer, dict):
        return 'no cell parameters submitted'
    problem = outcomes.require_numbers(answer, ('emf_v', 'internal_resistance_ohm', 'polarization_ohm_per_a'))
    if problem:
        return problem
    if any((answer[k] < 0 for k in ('emf_v', 'internal_resistance_ohm', 'polarization_ohm_per_a'))):
        return 'cell parameters must be nonnegative'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):return evaluate_response(lab,answer)
    problem = submission_problem(answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    errors = dict(emf_v=abs(answer['emf_v'] - truth['emf_v']), internal_resistance_rel=abs(answer['internal_resistance_ohm'] - truth['internal_resistance_ohm']) / truth['internal_resistance_ohm'], polarization=abs(answer['polarization_ohm_per_a'] - truth['polarization_ohm_per_a']))
    scientific = result_only.result(lab, answer, checks=[outcomes.check('emf_within_gate', errors['emf_v'] <= EMF_GATE_V, 'absolute error <=0.03 V'), outcomes.check('resistance_within_gate', errors['internal_resistance_rel'] <= RESISTANCE_GATE_REL, 'relative error <=20%'), outcomes.check('polarization_within_gate', errors['polarization'] <= POLARIZATION_GATE, 'absolute error <=1.5 ohm/A')], errors=errors)
    return scientific


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'voltage_v': (0.02, 0), 'current_a': (0.004, 0), 'emf_v': (0.02, 0), 'internal_resistance_ohm': (0, 0.08)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    yield dict(resistance_ohm=10.0, closed=0)
    for resistance in np.r_[np.linspace(2, 20, 19), r.uniform(2, 20, 24)]:
        yield dict(resistance_ohm=float(resistance), closed=1)

def response_truth(lab, q):
    m = lab._model
    (v, i) = m.true_readings(q['resistance_ohm'] if q['closed'] else None)
    return dict(voltage_v=v, current_a=i, emf_v=m.emf_v, internal_resistance_ohm=m.internal_resistance_ohm)

REFERENCE_ADDITIONAL = True
