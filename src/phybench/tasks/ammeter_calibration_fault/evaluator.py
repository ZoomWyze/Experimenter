"""Only original scientific answers and actual final response determine success."""
from phybench.core.public_diagnosis import same as same_diagnosis
import math
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, absolute_within
)
from phybench.core.outcomes import check, require_numbers
from phybench.core.result_only import result
from .model import FAULTS, RANGES
EVALUATOR_VERSION = 'ammeter_calibration_fault-result-only-v5.4-public-contract-v2'

def within(value, limit):
    """Include the declared boundary despite floating-point roundoff."""
    return value <= limit or math.isclose(value, limit, rel_tol=1e-12, abs_tol=0.)
def validate_answer(answer):
    if not isinstance(answer, dict):
        return 'no diagnosis submitted'
    problem = require_numbers(answer, ('zero_offset_div', 'low_shunt_ohm', 'high_shunt_ohm'))
    if problem:
        return problem
    if answer.get('fault_type') not in (*FAULTS,'other'):
        return 'unknown fault classification'
    curves = answer.get('response_coefficients')
    if not isinstance(curves, dict):
        return 'response_coefficients requires low and high arrays'
    for name in RANGES:
        row = curves.get(name)
        problem = validate_function(row, (0., .8))
        if problem: return problem
    return None
def curve_error(a,b):
    from phybench.core.finite_domain import polynomial_error
    return polynomial_error(a,b,(0.,.8))

def evaluate_episode(lab, answer):
    problem = validate_answer(answer)
    if problem:
        return result(lab, answer, problem=problem)
    truth = lab.truth()
    errors = {'zero_div': abs(answer['zero_offset_div']-truth['zero_offset_div'])}
    for name in RANGES:
        errors[name+'_shunt_relative'] = abs(answer[name+'_shunt_ohm']/truth[name+'_shunt_ohm']-1)
        errors[name+'_curve_div'] = curve_error(answer['response_coefficients'][name], lab._model.coefficients(name, original=True))
        errors[name+'_final_div'] = curve_error(lab._model.coefficients(name), [0., 100., 0., 0.])
    checks = [check('original_fault', same_diagnosis('ammeter_calibration_fault',answer['fault_type'],truth['fault_type']), 'initial fault classification'),
              check('initial_zero', within(errors['zero_div'],.5), 'absolute error <=0.5 div'),
              check('initial_shunts', all(within(errors[k+'_shunt_relative'],.05) for k in RANGES), 'each relative error <=5%'),
              check('initial_response', all(absolute_within(answer['response_coefficients'][k],lab._model.coefficients(k,original=True),(0.,.8),.5) for k in RANGES), 'maximum curve error <=0.5 div'),
              check('actual_repaired_response', all(absolute_within(lab._model.coefficients(k),[0.,100.],(0.,.8),.5) for k in RANGES), 'actual response within 0.5 div of 100*u')]
    return result(lab, answer, checks=checks, errors=report_errors(errors), verification_domain='both ranges; current/range=0..0.8')
