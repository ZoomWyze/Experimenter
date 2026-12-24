"""Opt-in final-result acceptance; legacy evaluators keep their own contracts."""
from __future__ import annotations

import copy

from . import scoring
from .execution import MAX_TOOL_REQUESTS, request_count
from .outcomes import check
from .observation_review import PUBLIC_CONTRACT

PROTOCOL = 'scientific-result-only-v1'
CONDITION_PROTOCOL = 'law-observation-2x2-v1'


class EvaluatorConfigurationError(ValueError):
    """The evaluator cannot safely grade a valid result with its current checks."""


SUBMISSION_VALIDITY_CONTRACT = (
    ' Required scientific numbers must be finite JSON numbers, not booleans or numeric strings. '
    'The first accepted submission closes the experiment. At most 200 requests, including '
    'errors and submit, are allowed. Success requires a valid submission, budget compliance '
    'and a correct final scientific result. Measurements, reasoning, hypothesis notes and prediction '
    'records are optional diagnostic submission fields. '
    'A correct final answer may pass without measurement records. Infrastructure failures '
    'are reported separately as infra_error. ' + PUBLIC_CONTRACT
)


def result(lab, answer, *, checks=(), errors=None, diagnostics=None, problem=None,
           verification_domain='task-declared', details=None):
    from phybench.tasks import get_task
    task = get_task(lab.task_id)
    if task.metadata.get('evaluation_protocol') != PROTOCOL:
        raise ValueError('task did not opt in to final-result acceptance')
    scientific_checks = [dict(row) for row in checks]
    from .observation_review import private_submission_problem
    if problem is None:
        problem=private_submission_problem(lab.task_id, answer.get('measurement_assessment') if isinstance(answer, dict) else None)
    valid = problem is None
    if valid and not scientific_checks:
        raise EvaluatorConfigurationError(
            "A valid result-only submission requires at least one task-specific scientific check"
        )
    # Reliability is a published final result on every level.
    diagnosis_assessed = True
    if diagnosis_assessed and valid:
        from .measurement_diagnosis import correct as measurement_diagnosis_correct
        scientific_checks.append(check('measurement_diagnosis', measurement_diagnosis_correct(lab, answer),
                                       'final anomaly judgment and localization are correct'))
    scientific = valid and bool(scientific_checks) and all(r['passed'] for r in scientific_checks)
    calls = request_count(lab)
    budget = calls <= MAX_TOOL_REQUESTS
    rows = scientific_checks + [check('request_budget', budget, 'at most 200 requests including submit')]
    if problem:
        rows.insert(0, check('valid_submission', False, problem))
    success = valid and budget and scientific
    failed = [r['id'] for r in rows if not r['passed']]
    payload = {
        'evaluation_protocol': PROTOCOL,
        'condition_protocol': task.metadata.get('condition_protocol', CONDITION_PROTOCOL),
        'valid': valid, 'passed': success, 'score': float(success),
        'status': 'passed' if success else ('invalid' if not valid else 'failed'),
        'reason': problem or ('all final-result requirements met' if success else 'failed results: ' + ', '.join(failed)),
        'version': task.metadata['version'], 'difficulty': lab.difficulty,
        'score_components': {}, 'score_weights': {}, 'hard_gates': [], 'failed_gates': failed,
        'outcome': {'success': success, 'scientific_result_correct': scientific,
                    'complete_task_success': success, 'budget_compliant': budget,
                    'evidence_sufficient': None, 'evidence_status': 'not_assessed',
                    'checks': rows, 'errors': errors or {}, 'verification_domain': verification_domain},
        'diagnostics': {**(diagnostics or {}),
                        'tool_requests': calls,
                        'measurement_diagnosis_assessed': diagnosis_assessed and valid},
        'details': details or {}, 'candidate_answer': copy.deepcopy(answer), 'truth': lab.truth(),
    }
    return scoring._attach_evaluator(payload, lab)
