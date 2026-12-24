"""Only initial scientific answer and actual terminal pressure response are judged."""
from phybench.core.public_diagnosis import same as same_diagnosis
import math
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, absolute_within, diagnostic_error
)
from phybench.core.outcomes import check,require_numbers
from phybench.core.result_only import result
from .model import FAULTS,PRESSURE_SCALE_PA
EVALUATOR_VERSION = 'venturi_meter_fault_diagnosis-result-only-v5.5-public-contract-v2'

def within(value, limit):
    """Include the declared boundary despite floating-point roundoff."""
    return value <= limit or math.isclose(value, limit, rel_tol=1e-12, abs_tol=0.)
def validate_answer(answer):
    if not isinstance(answer,dict):return 'no answer submitted'
    problem=require_numbers(answer,('a_pa_per_l_min','b_pa_per_l_min_squared','initial_tau_s'))
    if problem:return problem
    if answer.get('fault') not in (*FAULTS,'other'):return 'unknown fault classification'
    if answer['initial_tau_s']<=0:return 'initial_tau_s must be positive'
    row=answer.get('channel_coefficients')
    problem=validate_function(row,(0.,2500/PRESSURE_SCALE_PA))
    if problem:return problem
    return None

def curve_error(a,b):
    return diagnostic_error(a,b,(0.,2500/PRESSURE_SCALE_PA))

def evaluate_episode(lab,answer):
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    model=lab._model
    errors={'a_absolute':abs(answer['a_pa_per_l_min']-model.a),'b_absolute':abs(answer['b_pa_per_l_min_squared']-model.b),
            'tau_s':abs(answer['initial_tau_s']-model.initial_tau),
            'initial_curve_pa':curve_error(answer['channel_coefficients'],model.coefficients(True)),
            'final_curve_pa':curve_error(model.coefficients(),[0.,PRESSURE_SCALE_PA,0.,0.])}
    da=answer['a_pa_per_l_min']-model.a;db=answer['b_pa_per_l_min_squared']-model.b
    flow_points=[0.,2.]
    if db and 0 < -da/(2*db) < 2:flow_points.append(-da/(2*db))
    errors['flow_curve_pa']=max(abs(da*q+db*q*q) for q in flow_points)
    checks=[check('original_fault',same_diagnosis('venturi_meter_fault_diagnosis',answer['fault'],model.fault),'initial classification'),
        check('flow_pressure_calibration',within(errors['a_absolute'],2) and within(errors['b_absolute'],1),'a <=2 and b <=1 absolute error'),
        check('flow_pressure_curve',within(errors['flow_curve_pa'],2),'entire Q=0..2 L/min flow-pressure curve error <=2 Pa'),
        check('initial_response_time',within(errors['tau_s'],max(.1,.1*model.initial_tau)),'tau <=max(0.1s,10%) error'),
        check('original_channel_curve',absolute_within(answer['channel_coefficients'],model.coefficients(True),(0.,2500/PRESSURE_SCALE_PA),2),'initial max curve error <=2 Pa'),
        check('actual_healthy_channel',absolute_within(model.coefficients(),[0.,PRESSURE_SCALE_PA],(0.,2500/PRESSURE_SCALE_PA),2) and within(model.tau,1),'real max curve error <=2 Pa and tau <=1 s')]
    return result(lab,answer,checks=checks,errors=report_errors(errors),verification_domain='dp=0..2500 Pa; exact rational sign checks')
