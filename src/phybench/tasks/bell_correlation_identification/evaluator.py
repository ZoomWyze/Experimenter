"""Private new-condition verification, without measurement-count gates."""
import math
import numpy as np
from phybench.core.outcomes import check,require_numbers
from phybench.core import result_only
from phybench.core.response_expression import Program
EVALUATOR_VERSION='bell-result-only-1.7'

def submission_problem(lab,answer):
    if not isinstance(answer,dict):return 'Submit a response_model and chsh_max.'
    problem=require_numbers(answer,('chsh_max',))
    if problem:return problem
    try:
        program=Program(answer.get('response_model'),('alpha_deg','beta_deg','phase_deg','retardance_deg'))
        for a,b,p,c in verification_conditions(lab):
            result=program.run(dict(alpha_deg=float(a),beta_deg=float(b),phase_deg=float(p),retardance_deg=float(c)))
            if set(result)!={'correlation'} or np.shape(result['correlation'])!=() or not np.isreal(result['correlation']) or not math.isfinite(float(result['correlation'])):
                return 'response_model must return one finite real correlation throughout the apparatus domain.'
    except (ValueError,TypeError,ArithmeticError):return 'response_model must be a computable finite real correlation model.'
    return None

def evaluate_episode(lab,answer):
    problem=submission_problem(lab,answer)
    checks=[]
    if not problem:
        program=Program(answer['response_model'],('alpha_deg','beta_deg','phase_deg','retardance_deg'))
        pairs=verification_conditions(lab)
        errors=[]
        try:
            for a,b,p,c in pairs:
                predicted=program.run(dict(alpha_deg=float(a),beta_deg=float(b),phase_deg=float(p),retardance_deg=float(c)))['correlation']
                if np.shape(predicted)!=() or not np.isreal(predicted):raise ValueError('real scalar required')
                errors.append(abs(float(predicted)-float(lab._model.correlation(a,b,p,c))))
            checks.append(check('correlation_response',max(errors)<=.012))
        except (ValueError,TypeError,ArithmeticError):problem='response_model is not finite real over the apparatus domain.'
        checks.append(check('chsh_max',abs(answer['chsh_max']-lab.truth()['chsh_max'])<=.025))
    return result_only.result(lab,answer,checks=checks,problem=problem,
                             verification_domain='independent in-domain analyzer/two-retarder conditions and both-zero planar CHSH maximum')

def verification_conditions(lab):
    rng=np.random.default_rng(np.random.SeedSequence([lab.seed,9137]))
    values=rng.uniform(0,1,(73,4))*[180,180,360,360]
    return np.vstack((values,[[45,45,0,0],[45,45,90,90],[45,45,180,270],[45,45,270,180],[45,45,360,360],[0,0,0,90],[180,180,360,270]]))
