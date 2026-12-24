"""Opt-in composition of scientific and evidence conditions without weighted scores."""
from . import outcomes, evidence_outcomes


def invalid(problem, *, lab, **_):
    return evidence_outcomes.finish(lab, None, outcomes.result(lab, None, problem=problem), [])


def finish(*, lab, answer, gates, details=None, **_):
    scientific = [outcomes.check(g['id'], g['passed'], g.get('name', ''))
                  for g in gates if g['kind'] == 'outcome']
    evidence = [outcomes.check(g['id'], g['passed'], g.get('name', ''))
                for g in gates if g['kind'] != 'outcome']
    result = evidence_outcomes.finish(lab, answer,
        outcomes.result(lab, answer, checks=scientific, details=details), evidence)
    result['failed_gates'] += [r['id'] for r in evidence if not r['passed']]
    result['outcome']['scientific_failure_reasons'] = [r for r in scientific if not r['passed']]
    result['outcome']['evidence_failure_reasons'] = [r for r in evidence if not r['passed']]
    return result
