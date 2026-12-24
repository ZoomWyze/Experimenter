"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific accuracy and received isotope evidence booleans."""
from phybench.core import outcomes
from .inference import KEYS, LIMITS, LOWER, UPPER

def submission_problem(answer):
    if not isinstance(answer, dict):
        return 'no scientific answer submitted'
    problem = outcomes.require_numbers(answer, KEYS)
    if problem:
        return problem
    if answer.get('network_class') not in ('limited_recycling', 'strong_recycling'):
        return 'unknown network_class'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model,evaluate
    if is_model(answer):return evaluate(lab,answer)
    problem = submission_problem(answer)
    science = []
    evidence = []
    errors = {}
    diagnostics = {}
    if not problem:
        truth = lab.truth()
        for key, limit, lo, hi in zip(KEYS, LIMITS, LOWER, UPPER):
            error = abs(answer[key] - truth[key]) / limit
            errors[key] = float(error)
            science.append(outcomes.check('accuracy_' + key, error <= 1 + 1e-10 and lo <= answer[key] <= hi))
        science.append(outcomes.check('network_class', answer['network_class'] == truth['network_class']))
    result = result_only.result(lab, answer, checks=science, errors=errors, diagnostics=diagnostics, problem=problem, verification_domain='atom-mapped steady-state isotope subsystem and received prospective cluster evidence')
    from phybench.core.evaluator_freeze import normalize
    return normalize(result)
EVALUATOR_VERSION = 'isotope_flux_identification-result-only-v5.1-required-review-v1'


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'mass_fractions': (0.0003, 0), 'oxidative_flux': (0.015, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    for i in range(6):
        for j in range(5):
            yield dict(tracer_index=i, channel_index=j)

def response_truth(lab, q):
    m = lab._model
    from phybench.tasks.isotope_flux_identification.model import TRACERS, CHANNELS
    values = m.measure(TRACERS[q['tracer_index']], list(CHANNELS)[q['channel_index']])
    return dict(mass_fractions=np.pad(values, (0, 7 - len(values))), oxidative_flux=m.f)

REFERENCE_ADDITIONAL = True
