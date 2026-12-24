"""Strict event-report integrity for opt-in outcome experiments."""
from phybench.core import scoring
from .preparation_outcomes import PreparationLab
from .measured_lab import MeasuredLab
from .evidence_receipts import received


class ObtainedLab(PreparationLab):
    """Reuse episode IDs and successful image-consumption receipts for opt-in tasks."""
    def _call(self, name, arguments):
        # MeasuredLab._operation records rejected requests and returns a tool error
        # after submission; preserve that public boundary rather than raising.
        return MeasuredLab._call(self, name, arguments)


def reading_evidence(lab, answer, tolerances):
    supplied = answer.get('measurements', [])
    problem = None
    try:
        lab.validate_measurements(supplied)
    except (ValueError, TypeError, KeyError):
        problem = 'invalid measurement report'
    shown = [r for r in lab._displayed if received(lab, r['reading_id'])]
    ids, conditions, summaries = set(), [], {}
    for instrument, tolerance in tolerances.items():
        report = [r for r in supplied if isinstance(r, dict) and r.get('instrument') == instrument] if isinstance(supplied, list) else []
        display = [r for r in shown if r['instrument'] == instrument]
        match = scoring.match_readings(report, display, {'value': tolerance}, exact=('reading_id', 'instrument', 'unit'))
        ids.update(display[p['displayed_index']]['reading_id'] for p in match.within)
        conditions.append(scoring.gate('reading_' + instrument, 'reading',
            len(match.within) == len(report), 'every reported reading must match an obtained event within the public tolerance'))
        summaries[instrument] = match.summary()
    conditions.append(scoring.gate('reading_format', 'reading', problem is None and bool(supplied),
                                  'a nonempty well-formed event-linked measurement report is required'))
    return ids, conditions, summaries
