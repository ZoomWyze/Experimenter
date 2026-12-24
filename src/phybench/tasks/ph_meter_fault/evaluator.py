"""Final calibration relation and corrected sample, without evidence gates."""
from phybench.core.public_diagnosis import same as same_diagnosis
import math
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, absolute_within, diagnostic_error
)
from phybench.core.outcomes import require_numbers,check
from phybench.core.result_only import result
from .model import FAULT_TYPES
EVALUATOR_VERSION = 'ph_meter_fault-result-only-v7.4-public-contract-v2'

def within(value, limit):
    """Include the declared boundary despite floating-point roundoff."""
    return value <= limit or math.isclose(value, limit, rel_tol=1e-12, abs_tol=0.)
def curve_error(a,b):
    return diagnostic_error(a,b,(-3.,3.))

def validate_answer(answer):
    if not isinstance(answer,dict):return 'no scientific answer submitted'
    problem=require_numbers(answer,('corrected_sample_ph',))
    if problem:return problem
    if answer.get('fault_type') not in (*FAULT_TYPES,'other'):return 'unknown fault classification'
    row=answer.get('response_coefficients')
    problem=validate_function(row,(-3.,3.))
    if problem:return problem
    return None
def evaluate_episode(lab,answer):
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    truth=lab.truth();err=curve_error(answer['response_coefficients'],truth['response_coefficients'])
    sample=abs(answer['corrected_sample_ph']-truth['sample_ph'])
    return result(lab,answer,checks=[check('original_fault',same_diagnosis('ph_meter_fault',answer['fault_type'],truth['fault_type']),'original classification'),
        check('calibration_curve',absolute_within(answer['response_coefficients'],truth['response_coefficients'],(-3.,3.),.03),'whole-domain indicated pH error <=0.03'),
        check('corrected_sample',within(sample,.05),'sample pH error <=0.05')],
        errors=report_errors({'response_ph':err,'sample_ph':sample}),verification_domain='true pH=4..10; exact rational sign checks over the closed domain')
verify_scientific_outcome=evaluate_episode
