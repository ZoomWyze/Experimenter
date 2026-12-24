"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific and acquired-evidence collision outcomes."""
from phybench.core import outcomes
EVALUATOR_VERSION = 'collision_1d-result-only-v4.3-public-contract-v2'
READING_TOLERANCES = {'mass': 0.001, 'coast': 0.005, 'photogates': 5e-07}

def submission_problem(answer):
    if not isinstance(answer, dict):
        return 'no collision identification submitted'
    problem = outcomes.require_numbers(answer, ('recovery_coefficient', 'external_impulse_n_s'))
    if problem:
        return problem
    if not 0 <= answer['recovery_coefficient'] <= 1:
        return 'recovery_coefficient must be in [0, 1]'
    if answer.get('model_family') not in ('isolated_collision', 'fixed_external_impulse', 'inconclusive'):
        return 'unknown collision model family'

    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate
    if is_model(answer):
        return evaluate(lab, answer)
    problem = submission_problem(answer)
    if problem:
        result = result_only.result(lab, answer, problem=problem)
    else:
        truth = lab.truth()
        impulse = truth['external_impulse_n_s']
        e_error = abs(answer['recovery_coefficient'] - truth['e0'])
        j_error = abs(answer['external_impulse_n_s'] - impulse)
        scientific = result_only.result(lab, answer, checks=[outcomes.check('model_family', answer['model_family'] == ('fixed_external_impulse' if abs(impulse) > 1e-12 else 'isolated_collision')), outcomes.check('restitution', e_error <= max(0.05, 0.1 * truth['e0']) + 1e-12), outcomes.check('impulse', j_error <= max(0.005, 0.2 * abs(impulse)) + 1e-12)], errors=dict(restitution_absolute=e_error, impulse_absolute=j_error))
        result = scientific
    return result


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'velocity_a_after_m_s': (0.005, 0.01), 'velocity_b_after_m_s': (0.005, 0.01), 'restitution': (0.05, 0.1)}

def response_queries(seed, **options):
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 3912243]))
    temperature_c = options.get('temperature_c')
    for ma in (200, 350, 500):
        for mb in (200, 350, 500):
            for (ua, ub) in ((0.4, -0.4), (0.7, 0.2), (-0.1, -0.6)):
                yield dict(mass_a_g=ma, mass_b_g=mb, velocity_a_m_s=ua, velocity_b_m_s=ub)
    for _ in range(16):
        relative = float(rng.uniform(0.25, 1.2))
        ub = float(rng.uniform(-0.8, 0.8 - relative))
        yield dict(mass_a_g=int(rng.choice([200, 350, 500])), mass_b_g=int(rng.choice([200, 350, 500])), velocity_a_m_s=ub + relative, velocity_b_m_s=ub)

def response_truth(lab, q):
    t = lab.truth()
    a = q['mass_a_g'] / 1000
    b = q['mass_b_g'] / 1000
    ua = q['velocity_a_m_s']
    ub = q['velocity_b_m_s']
    e = t['e0']
    j = t['external_impulse_n_s']
    return dict(velocity_a_after_m_s=((a - e * b) * ua + (1 + e) * b * ub + j) / (a + b), velocity_b_after_m_s=((1 + e) * a * ua + (b - e * a) * ub + j) / (a + b), restitution=e)

def encode_fitted(answer):
    steps = []

    def step(name, expression):
        steps.append(dict(name=name, expression=expression))
    constants = dict(e0=answer['recovery_coefficient'], j=answer['external_impulse_n_s'])
    step('a', 'mass_a_g/1000')
    step('b', 'mass_b_g/1000')
    outputs = dict(velocity_a_after_m_s='((a-e0*b)*velocity_a_m_s+(1+e0)*b*velocity_b_m_s+j)/(a+b)', velocity_b_after_m_s='((1+e0)*a*velocity_a_m_s+(b-e0*a)*velocity_b_m_s+j)/(a+b)', restitution='e0')
    return dict(constants=constants, steps=steps, outputs=outputs)

REFERENCE_ADDITIONAL = False
