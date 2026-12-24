"""Original scientific answer and actual healthy terminal state, without evidence gates."""
from phybench.core.public_diagnosis import same as same_diagnosis
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, absolute_within, diagnostic_error
)
from phybench.core.outcomes import require_numbers,check
from phybench.core.result_only import result
from .model import FAULTS
def within(value,tolerance):return value<=tolerance*(1+1e-12)
EVALUATOR_VERSION = 'calorimeter_fault_diagnosis-result-only-v5.4-public-contract-v2'
def loss_error(a,b):
    return diagnostic_error(a,b,(0.,20.),outer_power=1)

def validate_answer(a):
    if not isinstance(a,dict):return 'no scientific answer submitted'
    problem=require_numbers(a,('cup_heat_capacity_j_k','probe_time_constant_s','solid_specific_heat_j_kg_k'))
    if problem:return problem
    if a.get('diagnosis') not in (*FAULTS,'other'):return 'unknown diagnosis'
    if any(a[k]<=0 for k in ('cup_heat_capacity_j_k','probe_time_constant_s','solid_specific_heat_j_kg_k')):return 'heat capacities and time constant must be positive'
    row=a.get('heat_loss_coefficients')
    return validate_function(row,(0.,20.),outer_power=1,sign='nonnegative')

def evaluate_episode(lab,answer):
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    t=lab._model.hidden
    errors={k:abs(answer[k]/t[k]-1) for k in ('cup_heat_capacity_j_k','probe_time_constant_s','solid_specific_heat_j_kg_k')}
    errors['heat_loss_w']=loss_error(answer['heat_loss_coefficients'],t['heat_loss_coefficients'])
    healthy=2<=lab.tau<=5 and .04<=lab.loss<=.12 and absolute_within([lab.loss,lab.quadratic],[0.],(0.,20.),2.4,outer_power=1)
    checks=[check('original_diagnosis',same_diagnosis('calorimeter_fault_diagnosis',answer['diagnosis'],t['fault']),'initial classification'),
        check('original_cup',within(errors['cup_heat_capacity_j_k'],.10),'relative error <=0.10'),
        check('original_probe',within(errors['probe_time_constant_s'],.15),'relative error <=0.15'),
        check('solid_specific_heat',within(errors['solid_specific_heat_j_kg_k'],.10),'relative error <=0.10'),
        check('original_loss_relation',absolute_within(answer['heat_loss_coefficients'],t['heat_loss_coefficients'],(0.,20.),.20,outer_power=1),'whole-domain heat-loss error <=0.20 W'),
        check('actual_healthy_system',healthy,'actual final thermal specifications')]
    return result(lab,answer,checks=checks,errors=report_errors(errors),verification_domain='temperature excess x=0..20 K; exact rational sign checks')
verify_scientific_outcome=evaluate_episode
