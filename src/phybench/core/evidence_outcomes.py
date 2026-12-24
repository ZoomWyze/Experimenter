"""Compose scientific correctness and acquired-evidence adequacy, without scores."""
from . import outcomes
from phybench.tasks import BUILTIN_TASKS


def finish(lab, answer, scientific_result, evidence):
    scientific = scientific_result['valid'] and all(
        row['passed'] for row in scientific_result['outcome']['checks']
        if row['id'] != 'request_budget')
    sufficient = scientific_result['valid'] and bool(evidence) and all(r['passed'] for r in evidence)
    checks = [r for r in scientific_result['outcome']['checks']
              if r['id'] not in ('request_budget', 'valid_submission')]
    checks.append(outcomes.check('evidence_sufficient', sufficient, 'all acquired-evidence requirements'))
    result = outcomes.result(lab, answer, checks=checks,
        errors=scientific_result['outcome']['errors'], diagnostics=scientific_result['diagnostics'],
        details=scientific_result['details'],
        problem=None if scientific_result['valid'] else scientific_result['reason'])
    result['outcome'].update(scientific_result_correct=bool(scientific),
        evidence_sufficient=bool(sufficient), complete_task_success=result['passed'],
        evidence_checks=evidence,
        evidence_protocol=BUILTIN_TASKS.get(lab.task_id).metadata['evidence_protocol'])
    return result
