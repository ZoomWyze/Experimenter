"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific and acquired-evidence booleans, with no weighted scores."""
from phybench.core import outcomes
from .model import PARAMETERS
from .calculation import valid_parameters
EVALUATOR_VERSION = 'competitive_adsorption_identification-result-only-v5.1-required-review-v1'
SCORE_WEIGHTS = {}

def parameter_tolerances(p):
    return [abs(p[0]) * 0.1, abs(p[1]) * 0.1, abs(p[2]) * 0.1, abs(p[3]) * 0.15, 0.05, abs(p[5]) * 0.25]

def supported(p, reference, dual):
    limits = parameter_tolerances(reference)
    return all((abs(p[j] - reference[j]) <= limits[j] + 1e-09 for j in (range(6) if dual else range(4)))) and (dual or p[4:] == [0.0, 0.0])

def submission_problem(lab, answer):
    if not isinstance(answer, dict) or not answer:
        return 'no committed scientific answer'
    try:
        valid_parameters(answer.get('parameters'))
    except (ValueError, TypeError, KeyError, OverflowError):
        return 'six finite scientific parameters within the public ranges are required'
    if answer.get('mechanism') not in ('single_domain', 'dual_domain'):
        return 'invalid mechanism'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):return evaluate_response(lab,answer)
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    actual = [truth[k] for k in PARAMETERS]
    p = answer['parameters']
    scientific = result_only.result(lab, answer, checks=[outcomes.check('mechanism_correct', answer['mechanism'] == truth['mechanism']), outcomes.check('parameters_correct', supported(p, actual, truth['mechanism'] == 'dual_domain'))], errors={k: abs(a - b) for k, a, b in zip(PARAMETERS, p, actual)})
    return scientific


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'effluent_a': (0.003, 0.002), 'effluent_b': (0.003, 0.002)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    for feed in ((1.0, 0.0), (0.0, 1.0), (0.6, 0.6)):
        for flow in (0.02, 0.08):
            yield dict(history=[[feed[0], feed[1], flow, 2.0]])
    for _ in range(10):
        yield dict(history=[[float(r.uniform(0, 1.2)), float(r.uniform(0, 1.2)), float(r.uniform(0.02, 0.08)), float(r.uniform(0.5, 4))] for j in range(int(r.integers(1, 4)))])

def response_truth(lab, q):
    m = lab._model
    from phybench.tasks.competitive_adsorption_identification.model import advance
    state = np.zeros((3, 3, 2))
    for (a, b, flow, d) in q['history']:
        (_, values, state) = advance(m.parameters, state, a, b, flow, d)
    return dict(effluent_a=values[-1, 0], effluent_b=values[-1, 1])

REFERENCE_ADDITIONAL = True
