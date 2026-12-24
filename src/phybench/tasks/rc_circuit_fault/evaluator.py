"""Initial quantitative circuit answer and real terminal operating state only."""
from phybench.core.public_diagnosis import same as same_diagnosis
import math
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, absolute_within, diagnostic_error
)
from phybench.core.outcomes import require_numbers,check
from phybench.core.result_only import result
from .model import FAULT_TYPES
EVALUATOR_VERSION = 'rc_circuit_fault-result-only-v7.4-public-contract-v2'

def within(value, limit):
    """Include the declared boundary despite floating-point roundoff."""
    return value <= limit or math.isclose(value, limit, rel_tol=1e-12, abs_tol=0.)
def current_error(a,b):
    return diagnostic_error(a,b,(0.,4.),outer_power=1)

def fault_set(value):return {value} if isinstance(value,str) and value in FAULT_TYPES else None
def validate_answer(answer):
    if not isinstance(answer,dict):return 'no scientific answer submitted'
    problem=require_numbers(answer,('resistance_ohm','capacitance_uf','sensor_offset_v','contact_resistance_ohm'))
    if problem:return problem
    if answer.get('fault_type') not in (*FAULT_TYPES,'other'):return 'unknown fault classification'
    row=answer.get('leak_current_coefficients')
    problem=validate_function(row,(0.,4.),outer_power=1,sign='nonnegative')
    if problem:return problem
    if answer['resistance_ohm']<=0 or answer['capacitance_uf']<=0:return 'R and C must be positive'
    return None
def evaluate_episode(lab,answer):
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    m=lab._model;t=m.initial
    errors=dict(resistance_relative=abs(answer['resistance_ohm']/t['resistance_ohm']-1),
                capacitance_relative=abs(answer['capacitance_uf']/t['capacitance_uf']-1),
                sensor_v=abs(answer['sensor_offset_v']-t['sensor_offset_v']),
                contact_ohm=abs(answer['contact_resistance_ohm']-t['contact_resistance_ohm']),
                leakage_ua=current_error(answer['leak_current_coefficients'],t['leak_current_coefficients']),
                final_leakage_ua=current_error([1e6/m.leak_ohm,m.q*1e6],[0.,0.]))
    healthy=(within(abs(m.r/m.nominal_r-1),.03) and within(abs(m.c/.001-1),.05) and within(abs(m.sensor_offset),.002) and within(m.contact_ohm,100) and absolute_within([1e6/m.leak_ohm,m.q*1e6],[0.],(0.,4.),.20,outer_power=1))
    checks=[check('original_fault',same_diagnosis('rc_circuit_fault',answer['fault_type'],t['fault_type']),'original classification'),
            check('original_resistance',within(errors['resistance_relative'],.03),'R relative error <=0.03'),
            check('original_capacitance',within(errors['capacitance_relative'],.05),'C relative error <=0.05'),
            check('original_sensor_zero',within(errors['sensor_v'],.005),'zero absolute error <=0.005 V'),
            check('original_connector',within(errors['contact_ohm'],150),'connector error <=150 ohm'),
            check('original_leak_current',absolute_within(answer['leak_current_coefficients'],t['leak_current_coefficients'],(0.,4.),.5,outer_power=1),'whole-domain current error <=0.5 uA'),
            check('actual_healthy_circuit',healthy,'actual final operating specifications')]
    return result(lab,answer,checks=checks,errors=report_errors(errors),verification_domain='capacitor V=0..4 V; exact rational sign checks')
verify_scientific_outcome=evaluate_episode
