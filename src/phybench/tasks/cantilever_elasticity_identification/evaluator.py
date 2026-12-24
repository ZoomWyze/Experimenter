"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific parameters and obtained cross-length evidence."""
from phybench.core import outcomes
from .spec import TASK
EVALUATOR_VERSION = 'cantilever_elasticity_identification-result-only-v4.3-public-contract-v2'

def submission_problem(answer):
    if not isinstance(answer, dict):
        return 'no beam identification submitted'
    problem = outcomes.require_numbers(answer, ('young_modulus_gpa', 'clamp_stiffness_nm_per_rad'))
    if problem:
        return problem
    if min(answer['young_modulus_gpa'], answer['clamp_stiffness_nm_per_rad']) <= 0:
        return 'modulus and stiffness must be positive'
    if answer.get('clamp_regime') not in ('near_rigid', 'compliant'):
        return 'clamp_regime must be near_rigid or compliant'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model,evaluate
    if is_model(answer):return evaluate(lab,answer)
    problem = submission_problem(answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    flexible = truth['clamp_stiffness_nm_per_rad'] < 500
    e = abs(answer['young_modulus_gpa'] - truth['young_modulus_gpa']) / truth['young_modulus_gpa']
    k = abs(answer['clamp_stiffness_nm_per_rad'] - truth['clamp_stiffness_nm_per_rad']) / truth['clamp_stiffness_nm_per_rad']
    scientific = result_only.result(lab, answer, checks=[outcomes.check('identified_beam', e <= 0.08, 'modulus relative error <=8%'), outcomes.check('clamp_regime', answer['clamp_regime'] == ('compliant' if flexible else 'near_rigid')), outcomes.check('clamp_stiffness', k <= 0.08 + 1e-09 if flexible else answer['clamp_stiffness_nm_per_rad'] >= 500, 'compliant relative error <=8%; near-rigid representative lower bound >=500 N m/rad')], errors=dict(modulus_relative=e, clamp_relative=k))
    return scientific


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'deflection_mm': (0.02, 0), 'young_modulus_gpa': (0, 0.08)}

def response_queries(seed, **options):
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 3912243]))
    rows = [dict(length_mm=length, load_n=load) for length in (100.0, 140.0, 180.0, 220.0) for load in (0.5, 1.0, 1.5)]
    for index in rng.permutation(len(rows)):
        yield rows[int(index)]

def response_truth(lab, q):
    from phybench.tasks.cantilever_elasticity_identification.model import deflection_mm, WIDTH_MM
    m = lab._model
    return dict(deflection_mm=deflection_mm(q['load_n'], q['length_mm'], WIDTH_MM, m.thickness_mm, m.modulus_gpa, m.clamp_nm_per_rad), young_modulus_gpa=m.modulus_gpa)

def encode_fitted(answer):
    steps = []

    def step(name, expression):
        steps.append(dict(name=name, expression=expression))
    constants = dict(E=answer['young_modulus_gpa'], K=answer['clamp_stiffness_nm_per_rad'], thickness=answer['thickness_mm'])
    step('length', 'length_mm/1000')
    outputs = dict(deflection_mm='1000*load_n*(length**3/(3*E*1e9*(.02*(thickness/1000)**3/12))+length**2/K)', young_modulus_gpa='E')
    return dict(constants=constants, steps=steps, outputs=outputs)

REFERENCE_ADDITIONAL = False
