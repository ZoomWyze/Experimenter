"""Initial kinetic function and actual reporter condition only."""
from phybench.core.public_diagnosis import same as same_diagnosis
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, reciprocal_within
)
from phybench.core.outcomes import require_numbers,check
from phybench.core.result_only import result
def within(v,t):return v<=t*(1+1e-12)
from phybench.core.finite_domain import reciprocal_relative_error as rational_error

from .model import REPORTER_STATES
EVALUATOR_VERSION = 'coupled_assay_diagnosis-result-only-v5.5-public-contract-v2'
DOMAIN=(.01,1.)
def validate_answer(a):
    if not isinstance(a,dict):return 'no scientific answer submitted'
    error=require_numbers(a,('vmax','activation_s'))
    if error:return error
    if a['vmax']<=0 or a['activation_s']<=0:return 'kinetic parameters must be positive'
    if a.get('reporter_state') not in (*REPORTER_STATES,'other') or a.get('activation') not in ('rapid','slow'):return 'invalid original classification'
    row=a.get('reporter_rate_coefficients')
    return validate_function(row,DOMAIN,sign='positive')

def evaluate_episode(lab,answer):
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    m=lab._model;t=m.truth();v,tau,c,q=m.current
    errors=dict(vmax_relative=abs(answer['vmax']/t['vmax']-1),activation_s=abs(answer['activation_s']-t['activation_s']),
                reporter_relative=rational_error(answer['reporter_rate_coefficients'],t['reporter_rate_coefficients'],DOMAIN),
                final_reporter_relative=rational_error([.05/c,1/c,q/c],[.05/c,1/c,0],DOMAIN))
    healthy=.04<=c<=.06 and reciprocal_within([.05/c,1/c,q/c],[.05/c,1/c,0],DOMAIN,.08) and np.array_equal(m.current[:2],m.initial[:2])
    return result(lab,answer,checks=[check('original_reporter',same_diagnosis('coupled_assay_diagnosis',answer['reporter_state'],t['reporter_state']),'initial reporter classification'),
        check('original_activation',answer['activation']==t['activation'],'intrinsic activation classification'),
        check('original_vmax',within(errors['vmax_relative'],.08),'relative error<=8%'),
        check('original_tau',within(errors['activation_s'],max(.15,.08*t['activation_s'])),'error<=max(0.15s,8%)'),
        check('original_reporter_relation',reciprocal_within(answer['reporter_rate_coefficients'],t['reporter_rate_coefficients'],DOMAIN,.08),'whole-domain rate error<=8%'),
        check('actual_healthy_reporter',healthy,'real reporter specification and preserved target')],errors=report_errors(errors),verification_domain='I=0.01..1 mM; exact rational sign checks')
verify_scientific_outcome=evaluate_episode
