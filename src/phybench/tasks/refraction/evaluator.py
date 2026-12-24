"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Uniform function-output acceptance, without prescribed optical measurements."""
import math
import numpy as np
from phybench.core import outcomes, scoring
from .model import WAVELENGTHS_NM
EVALUATOR_VERSION = 'refraction-result-only-v7.1-required-review-v1'

def ray_diagnostics(lab, a, b, verification_seed=None):
    """Auxiliary predictions on independent angles; never change acceptance."""
    rng = np.random.default_rng(np.random.SeedSequence([int(lab.seed if verification_seed is None else verification_seed), 628193]))
    errors = []
    correct = 0
    count = 0
    for wavelength in WAVELENGTHS_NM:
        n = a + b / (wavelength / 1000.0) ** 2
        if not math.isfinite(n) or n <= 1.0:
            return {'status': 'invalid_function', 'angle_rms_deg': None, 'tir_accuracy': None}
        for side in ('air_to_medium', 'medium_to_air'):
            for angle in rng.uniform(5.0, 75.0, 4):
                truth = lab._model.solve(incident_angle_deg=float(angle), wavelength_nm=wavelength, incident_side=side)
                sine = math.sin(math.radians(float(angle))) * (n if side == 'medium_to_air' else 1.0 / n)
                tir = abs(sine) > 1.0
                correct += int(tir == truth.total_internal_reflection)
                count += 1
                if not tir and (not truth.total_internal_reflection):
                    errors.append(math.degrees(math.asin(sine)) - truth.refracted_angle_deg)
    return {'status': 'evaluated', 'queries': count, 'tir_accuracy': correct / count, 'angle_rms_deg': float(np.sqrt(np.mean(np.square(errors)))) if errors else None, 'angle_comparisons': len(errors)}

def verify_scientific_outcome(lab, answer, verification_seed=None):
    if not isinstance(answer, dict):
        return result_only.result(lab, answer, problem='no optical model submitted')
    problem = outcomes.require_numbers(answer, ('cauchy_a', 'cauchy_b_um2'))
    if problem:
        return result_only.result(lab, answer, problem=problem)
    a, b = (float(answer['cauchy_a']), float(answer['cauchy_b_um2']))
    with np.errstate(over='ignore', invalid='ignore'):
        predicted = a + b / (np.array(WAVELENGTHS_NM) / 1000.0) ** 2
        true = np.array([lab._model.refractive_index(w) for w in WAVELENGTHS_NM])
        errors = np.abs(predicted - true) / true
    legal = bool(np.all(np.isfinite(predicted)) and np.all(predicted > 1.0))
    span = float(true[0] - true[-1])
    span_error = abs(float(predicted[0] - predicted[-1]) - span)
    checks = [outcomes.check('legal_index_function', legal, 'finite index > 1 throughout 450-650 nm')]
    checks.extend((outcomes.check(f'index_{w}', np.isfinite(e) and e <= 0.025, 'index error <= 2.5 percent') for w, e in zip(WAVELENGTHS_NM, errors)))
    checks.append(outcomes.check('dispersion_span', np.isfinite(span_error) and span_error <= max(0.005, 0.2 * abs(span)), 'blue-red span error <= max(0.005,20 percent of true span)'))
    return result_only.result(lab, answer, checks=checks, errors={**{f'index_{w}_relative': float(e) if np.isfinite(e) else None for w, e in zip(WAVELENGTHS_NM, errors)}, 'dispersion_span_absolute': span_error if np.isfinite(span_error) else None}, diagnostics={'independent_acquisitions': len(lab.measurements), 'observation_disturbance_exposed': lab._outlier_consumed, 'heldout_rays': ray_diagnostics(lab, a, b, verification_seed)})
verify_outcome = verify_scientific_outcome

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):return evaluate_response(lab,answer)
    from phybench.core.evaluator_freeze import normalize
    return normalize(verify_outcome(lab, answer))


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'refractive_index': (0.006, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912242]))
    temperature_c = options.get('temperature_c')
    for w in (450, 532, 650):
        yield dict(wavelength_nm=w)

def response_truth(lab, q):
    m = lab._model
    return dict(refractive_index=m.refractive_index(q['wavelength_nm']))

REFERENCE_ADDITIONAL = True
