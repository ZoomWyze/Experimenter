"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific accuracy and received cutoff evidence."""
from phybench.core import outcomes
from .contract import UNITS

def scientific_problem(a):
    if not isinstance(a, dict):
        return 'no scientific answer'
    p = outcomes.require_numbers(a, ('h_over_e', 'phi_eV', 'space_charge'))
    if p:
        return p
    if a.get('model_class') not in ('nominal', 'space_charge'):
        return 'unknown model_class'
    if not 2e-15 <= a['h_over_e'] <= 7e-15 or not 0.5 <= a['phi_eV'] <= 2 or (not 0 <= a['space_charge'] <= 0.5):
        return 'parameters outside public inference domain'
    if a['model_class'] == 'nominal' and a['space_charge'] != 0:
        return 'nominal requires space_charge zero'
    return None

def submission_problem(a):
    p = scientific_problem(a)
    if p:
        return p
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    p = submission_problem(answer)
    science = []
    evidence = []
    errors = {}
    diag = {}
    if not p:
        truth = lab.truth()
        errors = dict(h_over_e=abs(answer['h_over_e'] / truth['h_over_e'] - 1), phi_eV=abs(answer['phi_eV'] - truth['phi_eV']), space_charge=abs(answer['space_charge'] - truth['space_charge']))
        science = [outcomes.check('model_class', answer['model_class'] == truth['model_class'])] + [outcomes.check('accuracy_' + k, v <= limit + 1e-10) for (k, v), limit in zip(errors.items(), (0.04, 0.08, 0.04))]
    r = result_only.result(lab, answer, checks=science, errors=errors, diagnostics=diag, problem=p, verification_domain='effective photoelectric stopping relation and received cutoff brackets')
    from phybench.core.evaluator_freeze import normalize
    return normalize(r)
EVALUATOR_VERSION = 'photoelectric_effect_identification-result-only-v5.1-required-review-v1'


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'stopping_potential_v': (0.02, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for f in (500000000000000.0, 575000000000000.0, 650000000000000.0, 725000000000000.0, 800000000000000.0):
        for intensity in (0.25, 0.5, 0.75, 1.0):
            yield dict(frequency_hz=f, intensity=intensity)
    for _ in range(24):
        yield dict(frequency_hz=float(r.choice([500000000000000.0, 575000000000000.0, 650000000000000.0, 725000000000000.0, 800000000000000.0])), intensity=float(round(r.uniform(0.25, 1), 2)))

def response_truth(lab, q):
    m = lab._model
    return dict(stopping_potential_v=m.stopping_potential(q['frequency_hz'], q['intensity']))

REFERENCE_ADDITIONAL = False
