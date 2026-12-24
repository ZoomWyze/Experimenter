"""Trusted native-answer fixtures, separate from the public submission boundary.

Old science tests intentionally use truth parameters and skip acquisition. Supply
the now-required correct reliability result only when that result was omitted;
never repair an explicitly supplied wrong report or alter production grading.
"""
import copy
import importlib
import json
from pathlib import Path


def evaluate_fixture(lab,answer,*args,**kwargs):
    if isinstance(answer,dict) and 'measurement_assessment' not in answer and 'observation_review' not in answer:
        from phybench.core.measurement_diagnosis import targets
        answer=copy.deepcopy(answer);affected=targets(lab)
        answer['measurement_assessment']=dict(anomaly_detected=bool(affected),affected_readings=affected)
    module=importlib.import_module(f'phybench.tasks.{lab.task_id}.evaluator')
    return module.evaluate_episode(lab,answer,*args,**kwargs)


def unsubmitted_reference(lab,api):
    from phybench.robot_free.current_reference import ReferenceSession
    from phybench.robot_free.reference_review import observation_review
    from phybench.core.observation_review import private_report
    session=ReferenceSession(lab);api.reference_solve.__wrapped__(session)
    answer=copy.deepcopy(session.draft)
    answer['measurement_assessment']=private_report(observation_review(lab,answer))
    return answer


def runtime_index(spec):
    # Configuration filenames preserve historical identities. Select by their
    # declared current identity rather than inventing a filename from a version.
    matches=[]
    for p in Path(spec.config_dir).glob('*.json'):
        obj=json.loads(p.read_text(encoding='utf8'))
        if obj.get('version')==spec.metadata['version']:matches.append(obj)
    assert matches,f'No current configuration index for {spec.id}'
    return matches[0]


def replay_call(lab,name,arguments):
    if name=='submit':
        from tools.evaluation.audit_identification_result_only import submit_native_answer
        return submit_native_answer(lab,arguments)
    return getattr(lab,name)(**arguments)
