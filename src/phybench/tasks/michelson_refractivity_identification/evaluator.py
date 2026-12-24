"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent refractivity science and received cross-pressure evidence."""
from phybench.core import outcomes

def scientific_problem(a):
    if not isinstance(a, dict):
        return 'no scientific answer'
    problem = outcomes.require_numbers(a, ('coefficient', 'window_term'))
    if problem:
        return problem
    if a.get('classification') not in ('within_nominal', 'outside_nominal'):
        return 'unknown classification'
    if a.get('model_class') not in ('linear', 'pressure_curvature'):
        return 'unknown model_class'
    if not 0.0001 <= a['coefficient'] <= 0.0008 or not -4 <= a['window_term'] <= 4:
        return 'parameters outside public inference domain'
    if a['model_class'] == 'linear' and a['window_term'] != 0:
        return 'linear requires window_term zero'
    return None

def submission_problem(a):
    problem = scientific_problem(a)
    if problem:
        return problem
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
        errors = dict(coefficient=abs(answer['coefficient'] / truth['coefficient'] - 1), window_term=abs(answer['window_term'] - truth['window_term']))
        science = [outcomes.check('coefficient_accuracy', errors['coefficient'] <= 0.05 + 1e-10), outcomes.check('window_term_accuracy', errors['window_term'] <= 0.35 + 1e-10), outcomes.check('model_class', answer['model_class'] == truth['model_class']), outcomes.check('classification', answer['classification'] == truth['classification'])]
    result = result_only.result(lab, answer, checks=science, errors=errors, diagnostics=diagnostics, problem=problem, verification_domain='effective gas/fixture optical-path model and received prospective fringe records')
    from phybench.core.evaluator_freeze import normalize
    return normalize(result)
EVALUATOR_VERSION = 'michelson_refractivity_identification-result-only-v5.1-required-review-v1'


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'fringe_count': (0.03, 0.001)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    if temperature_c is None:
        raise ValueError('The specimen displayed temperature is required.')
    for pressure in np.r_[np.linspace(80, 120, 17), r.uniform(80, 120, 24)]:
        yield dict(pressure_kpa=float(round(pressure, 1)), temperature_c=float(temperature_c))

def response_truth(lab, q):
    m = lab._model
    return dict(fringe_count=m.fringe_count(q['pressure_kpa'], q['temperature_c']))

REFERENCE_ADDITIONAL = False

def response_domain_options(lab):
    return {"temperature_c": round(lab._model.temperature_c, 1)}
