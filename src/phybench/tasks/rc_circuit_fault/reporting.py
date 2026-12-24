"""Strict optional reports, independent of science and actual evidence coverage."""
from phybench.core.outcomes import check
from phybench.robot_free.obtained_readings import reading_evidence

def enforce_report(lab,answer,result):
    report=answer.get('measurements') if isinstance(answer,dict) else None
    if report is None or report==[]:
        ok=True;accuracy=None;integrity=None;status='not_reported'
    else:
        _,conditions,_=reading_evidence(lab,answer,{'resistance_ohm':.5,'supply_v':.0005,'capacitor_v':.0005,'elapsed_s':.05})
        ok=all(r['passed'] for r in conditions)
        accuracy=result['diagnostics'].get('reading_accuracy',0.)
        integrity=ok;status='consistent' if ok else 'inconsistent'
    result['diagnostics'].update(status=status,reading_accuracy=accuracy,evidence_integrity=integrity)
    row=check('reported_evidence_integrity',ok,'every supplied row matches one obtained episode display with exact identity/instrument/unit')
    result['outcome'].setdefault('evidence_checks',[]).append(row)
    if not ok:
        result['outcome'].update(evidence_sufficient=False,complete_task_success=False,success=False)
        result.update(passed=False,score=0.,status='failed' if result['valid'] else 'invalid')
        result['failed_gates'].append(row['id']);result['reason']='failed outcomes: '+', '.join(result['failed_gates'])
    result['outcome']['scientific_failure_reasons']=[r for r in result['outcome']['checks'] if not r['passed'] and r['id'] not in ('request_budget','evidence_sufficient')]
    result['outcome']['evidence_failure_reasons']=[r for r in result['outcome']['evidence_checks'] if not r['passed']]
    return result
