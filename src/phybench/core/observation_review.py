"""Shared public measurement review and its private evaluator translation."""
import copy
import math

from phybench_v2.core.observation import PUBLIC_CONTRACT


def submission_problem(task_id, review):
    """Check public report structure without looking at the hidden observations."""
    if not isinstance(review, dict) or set(review) != {'status', 'readings'}:
        return 'observation_review is required with status and readings.'
    if review['status'] not in ('consistent', 'questioned') or not isinstance(review['readings'], list):
        return 'Use observation_review status consistent or questioned and a readings array.'
    if (review['status'] == 'consistent') != (not review['readings']):
        return 'For observation_review, use consistent with an empty readings list, or questioned with identified readings.'
    for item in review['readings']:
        if not isinstance(item, dict):
            return 'Each observation_review reading must be an object.'
        if (not {'observation', 'quantity'} <= set(item)
              or set(item) - {'observation', 'quantity', 'explanation'}
              or not isinstance(item['observation'], dict) or not item['observation']
              or not isinstance(item['quantity'], str) or not item['quantity'].strip()
              or ('explanation' in item and not isinstance(item['explanation'], str))):
            return 'Each reviewed reading needs its returned observation identifiers and measured quantity.'
    return None


def schema(task_id):
    observation = {'type': 'object', 'minProperties': 1, 'description': 'Copy the identifiers returned with the reading (reading_id, event_id, emission_id, or sample_id and reading_index).'}
    item = {'type': 'object', 'properties': {
        'observation': observation,
        'quantity': {'type': 'string', 'minLength': 1, 'description': 'Instrument or measured quantity name.'},
        'explanation': {'type': 'string'},
    }, 'required': ['observation', 'quantity'], 'additionalProperties': False}
    description = ('Identify all unreliable acquired readings, each once, and no reliable readings; '
                   'the returned identifiers and measured quantities must match those readings.')
    return {'type': 'object', 'description': PUBLIC_CONTRACT, 'properties': {
        'status': {'type': 'string', 'enum': ['consistent', 'questioned'],
                   'description': 'Required scientific judgment: consistent for no unreliable readings, otherwise questioned.'},
        'readings': {'type': 'array', 'items': item,
                     'description': description + ' Use an empty list when none were identified.'},
    }, 'required': ['status', 'readings'], 'additionalProperties': False}


def private_report(review):
    """Reject malformed public reports without making them silently disappear."""
    if not isinstance(review, dict) or set(review) != {'status', 'readings'}:
        return {'invalid_public_review': True}
    if review['status'] not in ('consistent', 'questioned') or not isinstance(review['readings'], list):
        return {'invalid_public_review': True}
    return {'anomaly_detected': review['status'] == 'questioned',
            'affected_readings': copy.deepcopy(review['readings'])}


def private_submission_problem(task_id, report):
    """Validate the environment's translated report, without checking truth."""
    if (not isinstance(report, dict) or set(report) != {'anomaly_detected', 'affected_readings'}
            or type(report['anomaly_detected']) is not bool):
        return 'A valid observation_review is required in the final scientific result.'
    return submission_problem(task_id, {
        'status': 'questioned' if report['anomaly_detected'] else 'consistent',
        'readings': report['affected_readings'],
    })
