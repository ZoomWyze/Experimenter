"""Final original exchange law and actual seal, without evidence or path gates."""
import math
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, complex_within, diagnostic_tolerance_units
)
from phybench.core.outcomes import check,require_numbers
from phybench.core.result_only import result
EVALUATOR_VERSION = 'gas_seal_diagnosis-result-only-v5.4-public-contract-v2'

def within(value, limit):
    """Relative roundoff allowance also preserves tiny conductance limits."""
    return value <= limit or math.isclose(value, limit, rel_tol=1e-12, abs_tol=0.)
def validate_answer(answer):
    if not isinstance(answer,dict):return 'no answer submitted'
    problem=require_numbers(answer,('initial_gas_amount_mol',))
    if problem:return problem
    if answer['initial_gas_amount_mol']<=0:return 'initial gas amount must be positive'
    if answer.get('initial_seal_status') not in ('sealed','leaking') or answer.get('final_seal_status') not in ('sealed','leaking'):return 'unknown seal status'
    row=answer.get('leak_conductance_coefficients')
    return validate_function(row,(.1,.65),sign='nonnegative')

def evaluate_episode(lab,answer):
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    model=lab._model;truth=lab.truth();row=answer['leak_conductance_coefficients']
    original=[model.initial_k,model.initial_k*model.initial_beta]
    normalized=diagnostic_tolerance_units(row,[0],original,[0],(.1,.65),3e-12,.05)
    final=max(model.k*(1+model.beta*x) for x in (.1,.65))
    amount=abs(answer['initial_gas_amount_mol']/model.initial_n-1)
    checks=[check('initial_gas_amount',within(amount,.003),'relative error <=0.003'),
        check('original_seal_status',answer['initial_seal_status']==truth['initial_seal_status'],'original seal label'),
        check('original_exchange_law',complex_within(row,[0],original,[0],(.1,.65),3e-12,.05),'entire-domain conductance error within public tolerance'),
        check('final_seal_status',answer['final_seal_status']=='sealed','reported sealed terminal status'),
        check('actual_sealed_assembly',within(final,1e-12),'actual final K <=1e-12 over the public domain')]
    return result(lab,answer,checks=checks,errors=report_errors({'initial_gas_relative':amount,'conductance_tolerance_units':normalized,'final_conductance':final}),verification_domain='x=(P-101325)/101325 in [0.10,0.65]; exact rational sign checks including tolerance-floor crossings')
