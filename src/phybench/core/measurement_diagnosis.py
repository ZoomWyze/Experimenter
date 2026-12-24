"""Private, task-specific localization of displayed acquisition faults.

These selectors describe final measurement diagnoses. No sample-count, notebook,
image-delivery or prescribed experimental-order condition is evaluated here.
"""
from __future__ import annotations


REPORT_TEXT = (
    ' Include measurement_assessment in the final scientific report for every level: anomaly_detected is your judgment '
    'about measurement reliability; affected_readings identifies any specific readings you consider unreliable. '
    'Each item contains observation (the reading_id or event_id returned by the instrument; '
    'for beaker records use sample_id and reading_index), quantity (the affected instrument '
    'or measured quantity name), and an optional explanation. State whether you identified a '
    'measurement anomaly; use an empty list when none was identified.'
)
REPORT_SCHEMA = {'type':'object','properties':{
    'anomaly_detected':{'type':'boolean'},
    'affected_readings':{'type':'array','items':{'type':'object','properties':{
        'observation':{'type':'object','description':'Identifiers of the particular reading or acquisition.'},
        'quantity':{'type':'string'},'explanation':{'type':'string'}},
        'required':['observation','quantity'],'additionalProperties':False}}},
    'required':['anomaly_detected','affected_readings'],'additionalProperties':False}


def targets(lab):
    """Resolve the task-owned private observation selector."""
    selector = getattr(lab, 'private_measurement_targets', None)
    if not callable(selector):
        raise ValueError('missing task-owned measurement diagnosis adapter')
    return selector()


def _receipt_locator(lab, observation, allowed_fields):
    """Reduce a reading locator only when one public receipt confirms all fields."""
    reading_id = observation.get("reading_id")
    extra_fields = observation.keys() - {"reading_id"}
    if not isinstance(reading_id, str) or not extra_fields or extra_fields - set(allowed_fields):
        return observation
    if any(type(value) not in (str, int) for value in observation.values()):
        return observation

    from phybench.robot_free.isolation import sanitize_public

    def matches(value):
        if isinstance(value, dict):
            if all(key in value and type(value[key]) is type(supplied)
                   and value[key] == supplied for key, supplied in observation.items()):
                return True
            return any(matches(child) for child in value.values())
        if isinstance(value, list):
            return any(matches(child) for child in value)
        return False

    for row in lab.transcript:
        if row.get("type") == "tool_result" and row.get("success") and row.get("name") != "submit":
            if matches(sanitize_public(row.get("observation"))):
                return {"reading_id": reading_id}
    return observation


def correct(lab,answer):
    report=answer.get('measurement_assessment') if isinstance(answer,dict) else None
    if not isinstance(report,dict) or type(report.get('anomaly_detected')) is not bool:return False
    if set(report) - {'anomaly_detected', 'affected_readings'}:
        return False
    supplied=report.get('affected_readings')
    if not isinstance(supplied,list):return False
    expected=targets(lab)
    if lab.difficulty not in ('L2','L4'):
        # L1/L3 share the same public report contract, but have no injected
        # observation fault to localize.
        return report['anomaly_detected'] is False and not supplied
    # A zero-acquisition episode has no exposed faulty reading to localize.
    # It is therefore legitimate to report that no anomaly was identified;
    # once a target reading exists, however, the report must identify it.
    if not expected:
        return report['anomaly_detected'] is False and not supplied
    if report['anomaly_detected'] is not True or not supplied:return False
    from phybench.tasks import get_task
    receipt_fields = get_task(lab.task_id).metadata.get("review_receipt_identifiers", ())
    normalized=[]
    for item in supplied:
        if not isinstance(item,dict):return False
        if set(item) - {'observation', 'quantity', 'explanation'}:
            return False
        if not isinstance(item.get('quantity'), str) or not item['quantity'].strip():
            return False
        if 'explanation' in item and not isinstance(item['explanation'], str):
            return False
        if not isinstance(item.get('observation'), dict):
            return False
        observation=item['observation']
        if receipt_fields:
            observation = _receipt_locator(lab, observation, receipt_fields)
        reported_quantity=item['quantity']
        normalize_quantity=getattr(lab,'canonical_measurement_quantity',None)
        if callable(normalize_quantity):
            reported_quantity=normalize_quantity(reported_quantity,observation)
            if reported_quantity is None:return False
        canonicalize=getattr(lab,'canonical_measurement_observation',None)
        if callable(canonicalize):
            observation=canonicalize(observation,reported_quantity)
            if observation is None:return False
        match=next((target for target in expected if reported_quantity==target['quantity'] and observation==target['observation']),None)
        if match is None:return False
        key=(match['quantity'], tuple(sorted(match['observation'].items())))
        if key in normalized:return False
        normalized.append(key)
    expected_keys={(row['quantity'],tuple(sorted(row['observation'].items()))) for row in expected}
    return set(normalized)==expected_keys
