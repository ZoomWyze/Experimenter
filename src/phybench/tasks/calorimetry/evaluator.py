"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Non-compensatory thermochemical results and acquired evidence."""
from phybench.core import outcomes
from .spec import TASK
VERSION = TASK.metadata['version']
EVALUATOR_VERSION = 'calorimetry-result-only-v5.1-required-review-v1'
SCORE_WEIGHTS = {}

def submission_problem(answer):
    if not isinstance(answer, dict):
        return 'no calorimetry result submitted'
    problem = outcomes.require_numbers(answer, ('initial_temperature_c', 'max_temperature_c', 'delta_t_k', 'delta_h_kj_per_mol', 'heat_loss_per_s', 'slow_fraction'))
    if problem:
        return problem
    if answer['delta_t_k'] <= 0 or not 0 <= answer['heat_loss_per_s'] <= 0.012:
        return 'rise must be positive and cooling constant within 0-0.012 /s'
    if answer.get('heat_loss_regime') not in ('baseline', 'enhanced'):
        return 'heat_loss_regime must be baseline or enhanced'
    if not 0 <= answer['slow_fraction'] <= 1:
        return 'slow_fraction must be within 0..1'
    if (answer['heat_loss_regime'] == 'baseline') != (answer['slow_fraction'] == 0):
        return 'baseline requires slow_fraction=0; enhanced requires a positive fraction'
    return None

def evaluate_scalar_results(lab, answer):
    problem = submission_problem(answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    errors = {k: abs(answer[k] - truth[k]) for k in ('delta_h_kj_per_mol', 'delta_t_k', 'heat_loss_per_s')}
    errors['initial_temperature_c'] = abs(answer['initial_temperature_c'] - truth['mixed_initial_c'])
    errors['max_temperature_c'] = abs(answer['max_temperature_c'] - truth['max_temperature_c'])
    checks = [outcomes.check('enthalpy_accuracy', errors['delta_h_kj_per_mol'] <= 4.0, 'absolute error <=4 kJ/mol'), outcomes.check('adiabatic_rise', errors['delta_t_k'] <= 0.2, 'absolute error <=0.20 K'), outcomes.check('initial_temperature', errors['initial_temperature_c'] <= 0.1 + 1e-09, 'absolute error <=0.10 C'), outcomes.check('adiabatic_maximum', errors['max_temperature_c'] <= 0.3 + 1e-09, 'absolute error <=0.30 C'), outcomes.check('cooling_accuracy', errors['heat_loss_per_s'] <= 0.0004, 'absolute error <=0.0004 /s'), outcomes.check('heat_loss_regime', answer['heat_loss_regime'] == ('enhanced' if truth['slow_fraction'] > 0 else 'baseline')), outcomes.check('energy_consistent', abs(answer['delta_h_kj_per_mol'] + 8.36 * answer['delta_t_k']) <= 0.1 + 1e-09), outcomes.check('temperature_consistent', abs(answer['max_temperature_c'] - answer['initial_temperature_c'] - answer['delta_t_k']) <= 0.1 + 1e-09)]
    scientific = result_only.result(lab, answer, checks=checks, errors=errors)
    return scientific


def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):return evaluate_response(lab,answer)
    if not isinstance(answer, dict) or result_only.scoring.finite(answer.get('slow_fraction')) is False or isinstance(answer.get('slow_fraction'), bool) or not isinstance(answer.get('slow_fraction'), (int,float)):
        return result_only.result(lab, answer, problem='required finite scientific parameter: slow_fraction')
    base = evaluate_scalar_results(lab, answer)
    if not base["valid"]: return base
    checks = [c for c in base["outcome"]["checks"] if c["id"] != "request_budget"]
    delta = abs(answer['slow_fraction']-lab.truth()['slow_fraction'])
    checks.append(outcomes.check('slow_fraction',answer['slow_fraction'] == 0 if lab.truth()['slow_fraction'] == 0 else delta <= 0.05+1e-12, "absolute error <= 0.05"))
    return result_only.result(lab, answer, checks=checks, errors={**base["outcome"]["errors"],'slow_fraction':delta})


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'temperature_c': (0.1, 0), 'enthalpy_kj_mol': (1.0, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    for t in np.r_[[0, 5, 10, 20, 40, 80, 160, 320, 600], r.integers(1, 601, 32)]:
        yield dict(time_s=float(t))

def response_truth(lab, q):
    m = lab._model
    return dict(temperature_c=m.mixture_temperature(q['time_s']), enthalpy_kj_mol=m.delta_h_kj_per_mol)

REFERENCE_ADDITIONAL = True
