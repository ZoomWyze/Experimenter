"""Final motion law and localized measurement diagnosis; no prescribed workflow."""
import numpy as np
from phybench.core import result_only, scoring
from phybench.core.outcomes import check
from .validation import (verification_queries, displacement, window_means, POSITION_RMS_M,
                         POSITION_MAX_M, ACCELERATION_WINDOW_S, ACCELERATION_RELATIVE_RMS)

EVALUATOR_VERSION = 'gravity-result-only-v7.4-public-contract-v2'
G_RELATIVE_TOLERANCE = .02
READING_GATES = {'time_s': .0005, 'height_m': .005}  # Historical diagnostic clients only.


def finite_number(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and scoring.finite(value)


def submission_problem(answer):
    if not isinstance(answer,dict):
        return 'no scientific result submitted'
    if type(answer.get('gravity_constant')) is not bool:
        return 'gravity_constant must be boolean'
    if answer.get('g_unit') != 'm/s^2':
        return 'g_unit must be m/s^2'
    if answer['gravity_constant']:
        if not finite_number(answer.get('g_estimate_m_s2')) or answer['g_estimate_m_s2'] <= 0:
            return 'constant acceleration requires a positive finite g_estimate_m_s2'
    else:
        c = answer.get('fit_coefficients')
        if not isinstance(c,list) or not 2 <= len(c) <= 10 or not all(finite_number(x) for x in c):
            return 'nonconstant acceleration requires 2 to 10 finite fit_coefficients'
    return None


def verify_outcome(lab,answer,verification_seed=None):
    problem = submission_problem(answer)
    if problem:
        return result_only.result(lab,answer,problem=problem)
    p = lab._model.parameters
    constant = p.slope_m_s3 == 0.
    checks = [check('gravity_conclusion',answer['gravity_constant'] == constant)]
    errors = {}
    if constant:
        if answer['gravity_constant']:
            relative = abs(answer['g_estimate_m_s2']-p.base_g_m_s2)/p.base_g_m_s2
            errors['g_relative_error'] = relative
            checks.append(check('g_accuracy',relative <= G_RELATIVE_TOLERANCE+1e-12,'relative error <= 2%'))
    elif not answer['gravity_constant']:
        queries = verification_queries(lab,verification_seed)
        times = np.array([q[1] for q in queries])
        truth = np.array([q[0]-q[2] for q in queries])
        fitted = displacement(answer['fit_coefficients'],times)
        with np.errstate(over='ignore',invalid='ignore'):
            rms = float(np.sqrt(np.mean((fitted-truth)**2)))
            maximum = float(np.max(np.abs(fitted-truth)))
        horizon = .9*lab._model.longest_fall_s()
        starts = np.linspace(0.,horizon-ACCELERATION_WINDOW_S,61)
        actual = window_means([p.base_g_m_s2,p.slope_m_s3,p.curvature_m_s4],starts)
        reported = window_means(answer['fit_coefficients'],starts)
        with np.errstate(over='ignore',invalid='ignore'):
            relative = float(np.sqrt(np.mean((reported-actual)**2))/np.sqrt(np.mean(actual**2)))
        errors.update(position_rms_m=rms,position_max_m=maximum,acceleration_window_relative_rms=relative)
        checks += [check('model_position_rms',np.isfinite(rms) and rms <= POSITION_RMS_M+1e-12),
                   check('model_position_max',np.isfinite(maximum) and maximum <= POSITION_MAX_M+1e-12),
                   check('model_acceleration_accuracy',np.isfinite(relative) and relative <= ACCELERATION_RELATIVE_RMS+1e-12)]
    motion_correct = all(row['passed'] for row in checks)
    result = result_only.result(lab,answer,checks=checks,errors=errors,
        verification_domain='fixed observable flight domain and independent private conditions',
        diagnostics={'reports_assessed':False,
                     'motion_result_correct':motion_correct,
                     'experiment_activity': {
                         'release_count': len(lab._drops),
                         'distinct_release_heights': len({d['height_m'] for d in lab._drops}),
                         'hypothesis_notes': len(lab.hypotheses),
                         'interpretation': 'Descriptive activity only; not proof of reasoning quality.'}})
    return result


def evaluate_episode(lab,answer):
    from phybench.core.evaluator_freeze import normalize
    return normalize(verify_outcome(lab,answer))
