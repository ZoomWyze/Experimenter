"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent truth acceptance; display evidence lives in evidence.py."""
import json, math
import numpy as np
from phybench.core.outcomes import check, require_numbers
from .model import PROFILE_X
EVALUATOR_VERSION = 'string_resonance_identification-result-only-v5.1-required-review-v1'

def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate prediction field')
        result[key] = value
    return result

def modal_amplitudes(record):
    basis = np.sin(np.pi * np.outer(PROFILE_X, np.arange(1, 7)))
    return np.linalg.lstsq(basis, np.array(record['y0']) - 1j * np.array(record['y90']), rcond=None)[0]

def parse_prediction(text):
    try:
        value = json.loads(text, object_pairs_hook=_unique_object)
        if not isinstance(value, dict) or set(value) != {'length_m', 'tension_n', 'mode', 'frequency_hz'}:
            return None
        if any((isinstance(v, bool) or not isinstance(v, (int, float)) or (not math.isfinite(v)) for v in value.values())):
            return None
        L, F, n, f = (value[k] for k in ('length_m', 'tension_n', 'mode', 'frequency_hz'))
        return value if 0.6 <= L <= 1 and 2 <= F <= 8 and (n in (1, 2)) and (5 <= f <= 250) else None
    except (ValueError, TypeError, OverflowError):
        return None

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no density submitted'
    problem = require_numbers(answer, ('linear_density_kg_m', 'bending_rigidity_nm2'))
    if problem:
        return problem
    if not 0 <= answer['bending_rigidity_nm2'] <= 0.02:
        return 'bending_rigidity_nm2 must be within 0..0.02 N m^2'
    x = answer.get('linear_density_kg_m')
    if not 0.0001 <= x <= 0.02:
        return 'density must be finite in .0001..02 kg/m'
    if answer.get('nominal_consistency') not in ('within_nominal', 'outside_nominal'):
        return 'unknown nominal classification'
    return None

def evaluate_scalar_results(lab, answer):
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    t = lab.truth()
    error = abs(answer['linear_density_kg_m'] / t['linear_density_kg_m'] - 1)
    scientific = result_only.result(lab, answer, checks=[check('density_accuracy', error <= 0.05 + 1e-10), check('nominal_classification', answer['nominal_consistency'] == t['nominal_consistency'])], errors=dict(relative_density_error=error))
    output = scientific
    from phybench.core.evaluator_freeze import normalize
    return normalize(output)


def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):return evaluate_response(lab,answer)
    if not isinstance(answer, dict) or result_only.scoring.finite(answer.get('bending_rigidity_nm2')) is False or isinstance(answer.get('bending_rigidity_nm2'), bool) or not isinstance(answer.get('bending_rigidity_nm2'), (int,float)):
        return result_only.result(lab, answer, problem='required finite scientific parameter: bending_rigidity_nm2')
    base = evaluate_scalar_results(lab, answer)
    if not base["valid"]: return base
    checks = [c for c in base["outcome"]["checks"] if c["id"] != "request_budget"]
    delta = abs(answer['bending_rigidity_nm2']-lab.truth()['bending_rigidity_nm2'])
    checks.append(check('bending_rigidity_nm2',delta <= 0.001+1e-12, "absolute error <= 0.001"))
    return result_only.result(lab, answer, checks=checks, errors={**base["outcome"]["errors"],'bending_rigidity_nm2':delta})


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'phase0_mm': (0.03, 0.002), 'phase90_mm': (0.03, 0.002), 'linear_density_kg_m': (0, 0.05)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    for _ in range(64):
        yield dict(frequency_hz=float(r.integers(25, 1251) * 0.2), tension_n=float(r.integers(100, 401) * 0.02), length_m=float(r.integers(300, 501) * 0.002), drive_mm=float(round(r.uniform(0.2, 1), 3)))

def response_truth(lab, q):
    m = lab._model
    (a, b) = m.profile(q['frequency_hz'], q['length_m'], q['tension_n'], q['drive_mm'])
    return dict(phase0_mm=a, phase90_mm=b, linear_density_kg_m=m.mu)

REFERENCE_ADDITIONAL = True
