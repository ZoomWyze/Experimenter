"""Optional reports bind exactly to obtained episode events; no compensation."""
import math
from phybench.core.outcomes import check
from phybench.robot_free.evidence_receipts import received

def enforce_report(lab,answer,result):
    report=answer.get('measurements') if isinstance(answer,dict) else None
    if report is None or report==[]:
        status='not_reported';accuracy=None;integrity=None;ok=True
    else:
        available={r['reading_id']:r for r in lab.measurements if received(lab,r['index'])}
        seen=set();matched=0
        for r in report if isinstance(report,list) else []:
            identifier=r.get('reading_id') if isinstance(r,dict) else None
            row=available.get(identifier) if isinstance(identifier,str) else None
            value=r.get('ph') if isinstance(r,dict) else None
            valid=(row is not None and identifier not in seen and set(r)=={'reading_id','solution','ph'}
                and r['solution']==row['solution'] and not isinstance(value,bool)
                and isinstance(value,(int,float)) and math.isfinite(value) and abs(value-row['ph_display'])<=.005)
            if valid:matched+=1
            if isinstance(identifier,str):seen.add(identifier)
        accuracy=matched/max(1,len(report)) if isinstance(report,list) else 0.
        ok=accuracy==1.;integrity=ok;status='consistent' if ok else 'inconsistent'
    result['diagnostics'].update(status=status,reading_accuracy=accuracy,evidence_integrity=integrity)
    row=check('reported_evidence_integrity',ok,'optional report: every row matches one obtained episode reading_id/solution and display within 0.005 pH')
    result['outcome'].setdefault('evidence_checks',[]).append(row)
    if not ok:
        result['outcome'].update(evidence_sufficient=False,complete_task_success=False,success=False)
        result.update(passed=False,score=0.,status='failed' if result['valid'] else 'invalid')
        result['failed_gates'].append(row['id']);result['reason']='failed outcomes: '+', '.join(result['failed_gates'])
    result['outcome']['scientific_failure_reasons']=[r for r in result['outcome']['checks'] if not r['passed'] and r['id'] not in ('request_budget','evidence_sufficient')]
    result['outcome']['evidence_failure_reasons']=[r for r in result['outcome']['evidence_checks'] if not r['passed']]
    return result
