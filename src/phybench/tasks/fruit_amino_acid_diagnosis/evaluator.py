"""Only original scientific answers and actual final native recovery count."""
from phybench.core.public_diagnosis import same as same_diagnosis
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, reciprocal_within
)
from phybench.core.outcomes import require_numbers,check
from phybench.core.result_only import result
from .model import FAMILIES
EVALUATOR_VERSION = 'fruit_amino_acid_diagnosis-result-only-v5.3-public-contract-v2'
DOMAIN=(0.,.20)
def within(v,t):return v<=t*(1+1e-12)
from phybench.core.finite_domain import reciprocal_relative_error as rational_error

def validate_answer(a):
    if not isinstance(a,dict):return 'no scientific answer submitted'
    e=require_numbers(a,('recovered_umol','native_umol_per_g','extraction_fraction','retention_fraction'))
    if e:return e
    if a.get('diagnosis') not in (*FAMILIES,'other'):return 'unknown original diagnosis'
    if type(a.get('final_sample_id')) is not int or a['final_sample_id']<0:return 'final_sample_id must be a nonnegative integer'
    if a['recovered_umol']<0 or a['native_umol_per_g']<=0:return 'native amounts must be nonnegative and content positive'
    if not 0<=a['extraction_fraction']<=1 or not 0<=a['retention_fraction']<=1:return 'fractions must lie in0..1'
    row=a.get('matrix_response_coefficients')
    return validate_function(row,DOMAIN,sign='positive')

def evaluate_episode(lab,answer):
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    if answer['final_sample_id']>=len(lab.samples):return result(lab,answer,problem='unknown final_sample_id')
    t=lab.truth();s=lab.samples[answer['final_sample_id']];root=s.get('root')
    eligible=s['stage']=='flowthrough' and type(root) is int and 0<=root<len(lab.samples) and s['volume']>0 and s['spike']==0
    actual=float(s['native']);expected=t['native_umol_per_g']*lab.samples[root]['mass'] if eligible else 0.
    factor=lab._model.response_factor(s['pigment'],s['volume']) if eligible else 0.
    errors=dict(native_content_relative=abs(answer['native_umol_per_g']/t['native_umol_per_g']-1),
        extraction_absolute=abs(answer['extraction_fraction']-t['extraction_fraction']),
        retention_absolute=abs(answer['retention_fraction']-t['retention_fraction']),
        matrix_relative=rational_error(answer['matrix_response_coefficients'],t['matrix_response_coefficients'],DOMAIN),
        recovered_umol=abs(answer['recovered_umol']-actual))
    return result(lab,answer,checks=[check('original_diagnosis',same_diagnosis('fruit_amino_acid_diagnosis',answer['diagnosis'],t['family']),'original persistent condition'),
        check('native_content',within(errors['native_content_relative'],.05),'relative error<=5%'),
        check('original_extraction',within(errors['extraction_absolute'],.01),'absolute fraction error<=0.01'),
        check('original_retention',within(errors['retention_absolute'],.015),'absolute fraction error<=0.015'),
        check('original_matrix_relation',reciprocal_within(answer['matrix_response_coefficients'],t['matrix_response_coefficients'],DOMAIN,.08),'whole-domain relative response error<=8%'),
        check('actual_product',eligible and expected>0 and within(.90*expected,actual) and within(.94,factor),'actual unspiked flow-through recovery>=90% and response>=0.94'),
        check('reported_native_amount',within(errors['recovered_umol'],max(2.,.03*actual)),'amount error<=max(2umol,3%)')],errors=report_errors(errors),
        verification_domain='pigment concentration p=0..0.20 pigment/mL; exact rational sign checks',
        diagnostics=dict(selected_sample_id=s['id'],native_recovery=actual/expected if expected else None,actual_matrix_factor=factor))
verify_scientific_outcome=evaluate_episode
