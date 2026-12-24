"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent effective-transport science and received history evidence outcomes."""
from phybench.core import outcomes
from .model import PARAMETERS, LIMITS
from .inference import RELATIVE

def submission_problem(lab, answer):
    if not isinstance(answer, dict):
        return 'no submitted answer'
    if not answer:
        return 'commit scientific mechanism and parameters before submitting'
    p = answer.get('parameters')
    if not isinstance(p, list) or len(p) != 5 or any((outcomes.require_numbers({'value': v}, ('value',)) for v in p)):
        return 'five finite JSON scientific parameters required'
    if answer.get('mechanism') not in ('stationary', 'history_dependent'):
        return 'invalid mechanism'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    problem = submission_problem(lab, answer)
    science = []
    evidence = []
    errors = {}
    diagnostics = {}
    if not problem:
        truth = lab.truth()
        p = answer['parameters']
        science.append(outcomes.check('mechanism', answer['mechanism'] == truth['mechanism']))
        for i, (key, relative, domain) in enumerate(zip(PARAMETERS, RELATIVE, LIMITS)):
            delta = abs(p[i] - truth[key])
            tol = abs(truth[key]) * relative
            passed = (delta <= tol + 1e-10 if tol else p[i] == 0) and domain[0] <= p[i] <= domain[1]
            errors[key] = float(delta / tol if tol else delta)
            science.append(outcomes.check('accuracy_' + key, passed))
    result = result_only.result(lab, answer, checks=science, errors=errors, diagnostics=diagnostics, problem=problem, verification_domain='effective solution-diffusion/film polarization and complete received coupon pressure histories')
    from phybench.core.evaluator_freeze import normalize
    return normalize(result)
EVALUATOR_VERSION = 'membrane_transport_identification-result-only-v5.1-required-review-v1'


from .discovery import response_limits, response_queries, response_truth
