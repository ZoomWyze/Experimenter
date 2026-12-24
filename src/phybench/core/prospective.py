"""Observable scientific commitments, opt-in by task; never inspect hidden truth."""
from __future__ import annotations

import copy
import math

from phybench.agent.protocol import ToolResult
from .outcomes import check
from .scoring import finite


CONTRACT = (
    'Record a prospective quantitative prediction with record_prediction(statement, evidence_ids, predictions). '
    'Cite at least two already acquired independent evidence IDs. Each prediction is '
    '{quantity, conditions, value}; conditions use the task-specific fields listed below. '
    'Predictions are frozen before the predicted acquisition is generated, not merely before it is reopened. '
    'Acquire new observations under informative validation conditions. A successful commitment must '
    'match all its predictions within the published instrument tolerances. Failed predictions may be '
    'revised using new evidence; no hypothesis order or number of revisions is prescribed. '
    'Record IDs, metadata and prediction receipts never reveal hidden values. '
    'Optional measurement reports remain optional, but a supplied report needs at least 80 percent '
    'display agreement; fabricated or malformed reported rows count as mismatches. '
)


class ProspectiveLab:
    """Mixin used only by the six opted-in scientific tasks."""
    def on_capture_prepared(self, name, arguments, observation):
        """Studio defers receipts until safe images enter the model conversation."""
        self._prepared_capture = (name, copy.deepcopy(arguments), copy.deepcopy(observation))

    def on_model_images_selected(self, name, arguments, selected_images):
        from pathlib import Path
        pending = getattr(self, '_prepared_capture', None)
        self._prepared_capture = None
        if pending is None or pending[0] != name or pending[1] != arguments:
            return
        selected = {str(Path(r['image_path']).resolve()) for r in selected_images}
        observation = pending[2]
        def delivered(row):
            return bool(row.get('image_path')) and str(Path(row['image_path']).resolve()) in selected
        frames = observation.get('frames', [])
        if frames:
            # Preserve original sequence indices when image-budget sampling omits frames.
            observation['_delivered_frame_indices'] = [r.get('frame_index', i)
                for i, r in enumerate(frames) if isinstance(r, dict) and delivered(r)]
            observation['frames'] = [r for r in frames if isinstance(r, dict) and delivered(r)]
        if not delivered(observation):
            observation.pop('image_path', None)
        if observation.get('image_path') or observation.get('frames'):
            # Build the receipt while the corresponding acquisition is current,
            # then withhold its evidence until a model round consumes the images.
            old_receipts = set(getattr(self, '_evidence_receipts', set()))
            old_rows = {key: list(getattr(self, key)) for key in ('_displayed', '_measurements')
                        if isinstance(getattr(self, key, None), list)}
            self.on_capture_succeeded(name, arguments, observation)
            added_rows = {key: getattr(self, key)[len(rows):] for key, rows in old_rows.items()}
            added_receipts = set(getattr(self, '_evidence_receipts', set())) - old_receipts
            for key, rows in old_rows.items():
                setattr(self, key, rows)
            self._evidence_receipts = old_receipts
            if not hasattr(self, '_queued_visual_receipts'):
                self._queued_visual_receipts = []
            self._queued_visual_receipts.append((added_rows, added_receipts))

    def on_model_inputs_delivered(self):
        """A successful model round has consumed the preceding selected images."""
        queued = getattr(self, '_queued_visual_receipts', [])
        self._queued_visual_receipts = []
        for rows, identifiers in queued:
            for key, added in rows.items():
                getattr(self, key).extend(added)
            self._evidence_receipts.update(identifiers)

    def _record(self, *args, **kwargs):
        row = super()._record(*args, **kwargs)
        row['sequence'] = self._sequence
        return row

    def evidence_events(self):
        # Task-owned adapters define observation units, identities and availability.
        from importlib import import_module
        return import_module(f'phybench.tasks.{self.task_id}.evidence').events(self)

    def record_prediction(self, statement: str, evidence_ids: list, predictions: list):
        args = copy.deepcopy(dict(statement=statement, evidence_ids=evidence_ids, predictions=predictions))
        self._call('record_prediction', args)
        if self._submitted_answer is not None:
            return self._result('record_prediction', ToolResult(False, 'the submitted experiment is closed'))
        try:
            if not isinstance(statement, str) or not statement.strip():
                raise ValueError('state a testable relation or scientific claim')
            if (not isinstance(evidence_ids, list) or len(evidence_ids) < 2
                    or any(not isinstance(i, str) for i in evidence_ids)
                    or len(set(evidence_ids)) != len(evidence_ids)):
                raise ValueError('cite at least two distinct acquired evidence IDs as strings')
            available = self.evidence_events()
            selected = [e for e in available if e['id'] in evidence_ids]
            if set(evidence_ids) != {e['id'] for e in selected}:
                raise ValueError('evidence IDs must refer to observations already acquired in this track')
            if len({e['group'] for e in selected}) < 2:
                raise ValueError('evidence must include at least two independent acquisition groups')
            if not isinstance(predictions, list) or not 1 <= len(predictions) <= 12:
                raise ValueError('provide between one and twelve quantitative predictions')
            for p in predictions:
                if not isinstance(p, dict) or set(p) != {'quantity', 'conditions', 'value'}:
                    raise ValueError('each prediction needs exactly quantity, conditions and value')
                if not isinstance(p['quantity'], str) or not isinstance(p['conditions'], dict) or not p['conditions']:
                    raise ValueError('provide a quantity and explicit experimental conditions')
                if isinstance(p['value'], bool) or not isinstance(p['value'], (int, float)) or not finite(p['value']):
                    raise ValueError('predicted values must be finite numbers')
                self.validate_prediction(p)
            commitment = {**args, 'sequence': self._sequence,
                          'basis': copy.deepcopy(selected)}
            if not hasattr(self, '_predictions'):
                self._predictions = []
            self._predictions.append(commitment)
        except (ValueError, TypeError, KeyError) as exc:
            return self._result('record_prediction', ToolResult(False, str(exc)))
        return self._result('record_prediction', ToolResult(True, 'prediction frozen; acquire its validation observations',
                             {'prediction_id': len(self._predictions)-1}))

    def validate_prediction(self, prediction):
        from importlib import import_module
        import_module(f'phybench.tasks.{self.task_id}.evidence').validate_prediction(prediction)


def prediction_schema(description):
    from phybench.studio.contracts import function_schema
    return function_schema('record_prediction', CONTRACT + description,
        {'statement': {'type': 'string'},
         'evidence_ids': {'type': 'array', 'items': {'type': 'string'}, 'minItems': 2},
         'predictions': {'type': 'array', 'minItems': 1, 'maxItems': 12, 'items': {
             'type': 'object', 'properties': {
                 'quantity': {'type': 'string'}, 'conditions': {'type': 'object', 'additionalProperties': True},
                 'value': {'type': 'number'}},
             'required': ['quantity', 'conditions', 'value'], 'additionalProperties': False}}},
        ('statement', 'evidence_ids', 'predictions'))


def event(identifier, group, sequence, quantity, conditions, value, tolerance):
    return {'id': str(identifier), 'group': str(group), 'sequence': sequence,
            'quantity': quantity, 'conditions': conditions, 'value': value, 'tolerance': tolerance}


def validate_fields(prediction, quantity, fields):
    if prediction['quantity'] != quantity or set(prediction['conditions']) != set(fields):
        raise ValueError('prediction quantity must be ' + quantity + '; exact condition keys: ' + ', '.join(fields))
    if any(isinstance(v, bool) or not isinstance(v, (str, int, float))
           or isinstance(v, (int, float)) and not finite(v)
           for v in prediction['conditions'].values()):
        raise ValueError('conditions must be finite numeric settings or named strings')


def conditions_match(expected, observed):
    if set(expected) != set(observed):
        return False
    for key, value in expected.items():
        other = observed[key]
        if isinstance(value, (int, float)) and isinstance(other, (int, float)):
            tolerance = .011 if key == 'burette_ml' else .00051 if key == 'time_s' else 1e-6
            if abs(value-other) > tolerance:
                return False
        elif value != other:
            return False
    return True


def verify_prediction(lab, available, informative):
    """All targets of one commitment must be fresh, matched, and jointly informative."""
    for commitment in getattr(lab, '_predictions', []):
        # Revalidate the basis against current acquired evidence, not its saved snapshot alone.
        basis = [e for e in available if e['id'] in commitment['evidence_ids']
                 and e['sequence'] < commitment['sequence']]
        if ({e['id'] for e in basis} != set(commitment['evidence_ids'])
                or len({e['group'] for e in basis}) < 2):
            continue
        matched, used = [], set()
        for prediction in commitment['predictions']:
            candidates = [e for e in available if e['sequence'] > commitment['sequence']
                          and (e['id'], e['quantity'], tuple(sorted(e['conditions'].items()))) not in used
                          and e['group'] not in {b['group'] for b in basis}
                          and e['quantity'] == prediction['quantity']
                          and conditions_match(prediction['conditions'], e['conditions'])
                          and abs(prediction['value']-e['value']) <= e['tolerance']]
            if not candidates:
                break
            e = candidates[0]
            used.add((e['id'], e['quantity'], tuple(sorted(e['conditions'].items()))))
            matched.append(e)
        good = (len(matched) == len(commitment['predictions']) and informative(basis, matched, commitment))
        if good:
            return check('prospective_validation', True, 'an evidence-based commitment predicted newly generated informative observations')
    return check('prospective_validation', False, 'no frozen prediction supported by independent prior evidence and informative fresh validation')


def report_check(diagnostics):
    status = diagnostics.get('status')
    ok = status == 'not_reported' or (status in ('consistent', 'inconsistent')
                                    and diagnostics.get('reading_accuracy', 0) >= .8)
    return check('reported_evidence_integrity', ok, 'if supplied, at least 80 percent of reported instrument rows match acquired displays')


def enforce_report(result):
    row = report_check(result['diagnostics'])
    result['outcome'].setdefault('evidence_checks', []).append(row)
    if not row['passed']:
        result['outcome'].update(evidence_sufficient=False, complete_task_success=False, success=False)
        result['passed'], result['score'] = False, 0.0
        result['status'] = 'failed' if result['valid'] else 'invalid'
        if row['id'] not in result['failed_gates']:
            result['failed_gates'].append(row['id'])
        result['reason'] = 'failed outcomes: ' + ', '.join(result['failed_gates'])
    return result
