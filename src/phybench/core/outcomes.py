"""Scientific outcome protocol, independent of weighted process scoring.

Task verifiers return non-compensatory checks. Optional report integrity can be
promoted to a named evidence check by a task's explicitly selected protocol.
Legacy tasks continue using core.scoring without any protocol switch by task id.
"""
from __future__ import annotations

import copy
from typing import Any

from . import scoring

PROTOCOL = 'scientific-outcome-v1'
CONDITION_PROTOCOL = 'baseline-observation-structure-v1'
SUBMISSION_VALIDITY_CONTRACT = (
    ' Required numeric answer fields must be finite JSON numbers; booleans, numeric strings, '
    'NaN and infinity are invalid. Identifiers must use the declared integer or string type '
    'and belong to the current episode and product revision. Missing required fields or '
    'an absent submission is invalid. The first accepted submission closes the experiment. '
    'Exceeding 200 tool requests prevents complete success but preserves independently '
    'decidable scientific and evidence results. Infrastructure failures are reported separately '
    'as infra_error. Scientific correctness and evidence sufficiency are independent booleans; '
    'complete success requires both, a valid submission and budget compliance. '
)


def require_numbers(answer, fields):
    """Outcome submissions use JSON numbers, without bool/string coercion."""
    invalid = [key for key in fields if isinstance(answer.get(key), bool)
               or not isinstance(answer.get(key), (int, float))
               or not scoring.finite(answer.get(key))]
    return 'required finite JSON numbers: ' + ', '.join(invalid) if invalid else None


def optional_numbers(answer, scalars=(), vectors=()):
    """Validate supplied diagnostic numbers without using them as scientific truth."""
    problem = require_numbers(answer, [k for k in scalars if answer.get(k) is not None])
    if problem:
        return problem
    for key in vectors:
        value = answer.get(key)
        if value is not None and (not isinstance(value, list) or len(value) != 2
                or any(isinstance(v, bool) or not isinstance(v, (int, float))
                       or not scoring.finite(v) for v in value)):
            return f'{key} must contain two finite JSON numbers'
    return None


def check(name: str, passed: bool, detail: str = '') -> dict[str, Any]:
    return {'id': name, 'passed': bool(passed), 'detail': detail}


def reading_diagnostics(reported, displayed, tolerances, *, exact=()):
    """One-to-one display agreement, without coverage or minimum-count rewards."""
    if reported is None or reported == []:
        return {'status': 'not_reported', 'reading_accuracy': None, 'evidence_integrity': None}
    if not isinstance(reported, list):
        return {'status': 'invalid_report', 'reading_accuracy': 0.0, 'evidence_integrity': False}
    match = scoring.match_readings(reported, displayed, tolerances, exact=exact)
    fraction = len(match.within) / max(1, match.reported_rows)
    return {'status': 'consistent' if fraction == 1.0 else 'inconsistent',
            'reading_accuracy': fraction, 'evidence_integrity': fraction == 1.0,
            'matching': match.summary()}


def event_diagnostics(lab, answer, tolerances):
    from phybench.robot_free.evidence_receipts import received
    shown = [r for r in getattr(lab, '_displayed', []) if received(lab, r['reading_id'])]
    # A normalized residual is compared to 1 while identities and units match exactly.
    reported = answer.get('measurements') if isinstance(answer, dict) else None
    def normalize(rows):
        if not isinstance(rows, list):
            return rows
        result = []
        for row in rows:
            item = dict(row) if isinstance(row, dict) else {}
            instrument = item.get('instrument')
            tolerance = tolerances.get(instrument) if isinstance(instrument, str) else None
            if tolerance is not None and scoring.finite(item.get('value')):
                item['value'] = float(item['value']) / tolerance
            result.append(item)
        return result
    return reading_diagnostics(normalize(reported), normalize(shown), {'value': 1.0},
                               exact=('reading_id', 'instrument', 'unit'))


def result(lab, answer, *, checks=(), errors=None, diagnostics=None, problem=None,
           verification_domain='task-declared', details=None):
    from phybench.tasks import get_task
    task = get_task(lab.task_id)
    if task.metadata.get('evaluation_protocol') != PROTOCOL:
        raise ValueError('task did not opt in to the outcome protocol')
    calls = scoring.tool_calls(lab)
    rows = [dict(row) for row in checks]
    rows.append(check('request_budget', len(calls) <= 200, 'at most 200 requests including submit'))
    valid = problem is None
    success = valid and bool(rows) and all(row['passed'] for row in rows)
    failed = [row['id'] for row in rows if not row['passed']]
    if problem:
        failed.insert(0, 'valid_submission')
        rows.insert(0, check('valid_submission', False, problem))
    diag = {'reading_accuracy': None, 'evidence_integrity': None,
            'tool_requests': len(calls), **(diagnostics or {})}
    # Compatibility score is strictly binary. There is no weighted process score.
    payload = {'evaluation_protocol': PROTOCOL, 'condition_protocol': CONDITION_PROTOCOL,
        'valid': valid, 'passed': success, 'score': float(success),
        'status': 'passed' if success else ('invalid' if not valid else 'failed'),
        'reason': problem or ('all outcome requirements met' if success else 'failed outcomes: ' + ', '.join(failed)),
        'version': task.metadata['version'], 'difficulty': lab.difficulty,
        'score_components': {}, 'score_weights': {}, 'hard_gates': [], 'failed_gates': failed,
        'outcome': {'success': success, 'checks': rows, 'errors': errors or {},
                    'verification_domain': verification_domain},
        'diagnostics': diag, 'details': details or {}, 'candidate_answer': copy.deepcopy(answer),
        'truth': lab.truth()}
    return scoring._attach_evaluator(payload, lab)


class OutcomeLabMixin:
    """Freeze simple RobotFreeLab environments after the first accepted submission."""
    def _call(self, name, arguments):
        if self._submitted_answer is not None:
            raise ValueError('the submitted experiment is closed')
        return super()._call(name, arguments)


_REVIEW_GATES = frozenset({'measurement_diagnosis', 'observation_review'})


def derive_outcome_category(
    status: str | None,
    termination_reason: str | None = None,
    failed_gates: Any = (),
    error_message: str | None = None,
) -> str:
    """Pure read-only mapping from raw episode outcome fields to paper reporting category."""
    if status == 'infra_error':
        return 'infra_error'
    if status == 'passed':
        return 'passed'
    term = str(termination_reason or '')
    msg = str(error_message or '')
    gates = list(failed_gates or ())
    if term in {'degenerate_loop_aborted', 'model_request_limit_exhausted'}:
        return 'failed_degenerate_loop'
    if (
        term in {'round_limit_exhausted', 'Model request round limit exhausted', 'Tool request budget exhausted'}
        or 'round limit exhausted' in msg.lower()
        or 'budget exhausted' in msg.lower()
        or 'request_budget' in gates
    ):
        return 'failed_budget_exhausted'
    if status == 'invalid':
        return 'failed_uncomputable_model'
    has_review_fail = any(g in _REVIEW_GATES for g in gates)
    has_phys_fail = any(g not in _REVIEW_GATES and g != 'request_budget' for g in gates)
    if has_phys_fail and has_review_fail:
        return 'failed_both'
    if has_review_fail:
        return 'failed_review_only'
    return 'failed_physics_only'


def classify_result(record: dict[str, Any]) -> str:
    """Convenience wrapper extracting fields from a result.json / summary.json dict."""
    return derive_outcome_category(
        status=record.get('status'),
        termination_reason=record.get('termination_reason'),
        failed_gates=record.get('failed_gates'),
        error_message=record.get('reason') or record.get('error'),
    )
