"""Opt-in acquired-evidence helpers for migrated preparation tasks only."""
import uuid
import copy
import math

from phybench.core import outcomes, scoring
from phybench.core.prospective import ProspectiveLab
from .measured_lab import MeasuredLab
from .evidence_receipts import MeasuredEvidenceReceipts, delivered_views, mark, received


def number(value, low, high, name):
    """Preparation controls follow the same finite JSON-number schema as Studio.

    This opt-in boundary leaves unmigrated MeasuredLab experiments unchanged.
    """
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite JSON number')
    if not low<=value<=high:
        raise ValueError(f'{name} must be between {low} and {high}')
    return float(value)


class DeliveredEvidenceReceipts:
    """Credit selected instrument images only after a successful model request."""
    on_capture_prepared = ProspectiveLab.on_capture_prepared
    on_model_images_selected = ProspectiveLab.on_model_images_selected
    on_model_inputs_delivered = ProspectiveLab.on_model_inputs_delivered


class PreparationLab(DeliveredEvidenceReceipts, outcomes.OutcomeLabMixin, MeasuredEvidenceReceipts, MeasuredLab):
    """Episode-bound numeric-string record IDs retain acquisition ordering."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._record_namespace = uuid.uuid4().int * 1000000

    def _record(self, instrument, value, unit, **condition):
        row = super()._record(instrument, value, unit, **condition)
        row['reading_id'] = str(self._record_namespace + len(self._displayed))
        row['sequence'] = self._sequence
        return row

    def on_capture_succeeded(self, name, arguments, observation):
        views = delivered_views(observation)
        latest = {view: max((r['sequence'] for r in self._latest.values()
                            if self.measurement_views[r['instrument']] == view), default=-1)
                  for view in views}
        mark(self, [r['reading_id'] for r in self._displayed
                    if self.measurement_views[r['instrument']] in views
                    and r['sequence'] == latest[self.measurement_views[r['instrument']]]])

    def _accept(self, name, answer):
        def action():
            if not isinstance(answer.get('reasoning'), str):
                raise ValueError('reasoning must be a string')
            self.validate_measurements(answer.get('measurements'))
            self._submitted_answer = copy.deepcopy(answer)
            return {'submitted': True}
        return self._operation(name, answer, action)


def reading_evidence(lab, answer, tolerances):
    """Match received displays directly, without running a legacy score evaluator."""
    supplied = answer.get('measurements', [])
    supplied = supplied if isinstance(supplied, list) else []
    valid = all(isinstance(r, dict) and isinstance(r.get('instrument'), str) and r.get('instrument') in tolerances
                and isinstance(r.get('reading_id'), str)
                and not outcomes.require_numbers(r, ('value',))
                and r.get('unit') == lab.measurement_units.get(r.get('instrument'))
                for r in supplied)
    identifiers, checks, summaries = set(), [], {}
    for instrument, tolerance in tolerances.items():
        reported = [r for r in supplied if isinstance(r, dict) and r.get('instrument') == instrument]
        shown = [r for r in lab._displayed if r['instrument'] == instrument and received(lab, r['reading_id'])]
        if not shown and not reported:
            continue
        match = scoring.match_readings(reported, shown, {'value': tolerance},
                                       exact=('reading_id', 'instrument', 'unit'))
        identifiers.update(shown[p['displayed_index']]['reading_id'] for p in match.within)
        checks.append(outcomes.check('reading_' + instrument, bool(match.within) and match.fraction_within >= .8,
                                     'at least 80% one-to-one display matches for this instrument'))
        summaries[instrument] = match.summary()
    checks.append(outcomes.check('reading_format', valid and bool(supplied),
                                 'known instruments, finite JSON numbers and exact episode identities/units'))
    return identifiers, checks, summaries
