"""Instrument events for new research pilots, independent of task identities.

The private selectors never cross a public tool. No science or per-task routing
lives here. Acquisitions, immutable displays and received images remain distinct.
"""
from __future__ import annotations

import copy
import hashlib
import math

from phybench.core.outcomes import OutcomeLabMixin
from phybench.core.observation_review import private_submission_problem
from phybench.robot_free.measured_lab import MeasuredLab


class ResearchLab(OutcomeLabMixin, MeasuredLab):
    accepts_equivalent_observation_ids = True
    difficulties = ('L1', 'L2', 'L3', 'L4')
    views = ('overview', 'apparatus', 'instruments', 'meter', 'plot')
    instrument_views = ('meter', 'plot')

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.events = []
        self._fault_targets = []
        self._acquisitions = 0
        digest = hashlib.sha256(f'{self.task_id}/{self.seed}/display'.encode()).digest()
        self._fault_index = 1 + digest[0] % 4
        self._fault_sign = 1 if digest[1] % 2 else -1
        # Sparse throughout the acquisition sequence, rather than one early
        # defect that can always be flushed by preliminary calibration.
        # Gaps preserve clean independent repeats and never alter science RNG.
        self._fault_indices = {self._fault_index}
        index=self._fault_index
        ordinal=0
        while index<200:
            gap=hashlib.sha256(digest+ordinal.to_bytes(4,'little')).digest()[0]
            index+=7+gap%5
            self._fault_indices.add(index)
            ordinal+=1
        self._scene = {}

    def _acquire_values(self, values, *, conditions, fault_channel, fault_offset):
        """Values: (instrument, value, unit, decimal places), one acquired event."""
        event_id = f'e{len(self.events):04d}'
        first = len(self._displayed)
        faulty = self.difficulty in ('L2', 'L4') and self._acquisitions in self._fault_indices
        for instrument, value, unit, digits in values:
            clean = round(float(value), digits)
            shown = round(clean + self._fault_sign * fault_offset, digits) if faulty and instrument == fault_channel else clean
            row = self._record(instrument, shown, unit, event_id=event_id, **conditions)
            if shown != clean:
                self._fault_targets.append({'observation': {'reading_id': row['reading_id']}, 'quantity': instrument})
        self.events.append({'event_id': event_id, 'conditions': copy.deepcopy(conditions),
                            'reading_ids': [row['reading_id'] for row in self._displayed[first:]]})
        self._acquisitions += 1
        return {'event_id': event_id, **conditions}

    def private_measurement_targets(self):
        return copy.deepcopy(self._fault_targets)

    def canonical_measurement_observation(self, observation, quantity):
        """Validate research-lab identifiers against the displayed record."""
        if (not isinstance(observation, dict) or not observation
                or set(observation) - {'reading_id', 'event_id'}
                or any(not isinstance(value, str) for value in observation.values())):
            return None
        rows = [row for row in self._displayed if row['instrument'] == quantity
                and all(row.get(key) == value for key, value in observation.items())]
        return {'reading_id': rows[0]['reading_id']} if len(rows) == 1 else None

    def _submit_answer(self, answer, validate):
        def action():
            problem = private_submission_problem(self.task_id, answer.get('measurement_assessment')) or validate(self, answer)
            if problem:
                raise ValueError(problem)
            self._submitted_answer = copy.deepcopy(answer)
            return {'submitted': True}
        return self._operation('submit', answer, action)

    def scene_state(self):
        rows = [] if not self.events else [r for r in self._displayed if r['event_id'] == self.events[-1]['event_id']]
        return copy.deepcopy({'readings': rows, 'events': self.events, 'displayed': self._displayed, **self._scene})


def checked(reply):
    if not reply.get('success'):
        raise RuntimeError(reply.get('message', 'experiment operation failed'))
    return reply['observation']


class DisplayReference:
    """Developer reference uses repeated displayed values, never fault selectors.

    Visual use is explicitly privileged CPU display oracle, not pixel recognition.
    No measurement-count rule is added to the evaluator.
    """
    def __init__(self, lab):
        self.lab = lab
        self.questioned = []
        self.oracle = bool(lab.visual_only)

    def repeat(self, operation, **kwargs):
        import numpy as np
        groups = []
        for _ in range(3):
            receipt = checked(getattr(self.lab, operation)(**kwargs))
            if self.lab.visual_only:
                checked(self.lab.observe(view='meter', tag=f'ref-{len(self.lab.events)}'))
                self.lab._display_oracle = True
                rows = [r for r in self.lab.reference_readings() if r['event_id'] == receipt['event_id']]
            else:
                rows = receipt['readings']
            groups.append(rows)
        medians = np.median([[r['value'] for r in rows] for rows in groups], axis=0)
        for rows in groups:
            for row, median in zip(rows, medians):
                if not math.isclose(row['value'], float(median), abs_tol=1e-10):
                    self.questioned.append({'observation': {'reading_id': row['reading_id']}, 'quantity': row['instrument']})
        return {row['instrument']: float(median) for row, median in zip(groups[0], medians)}

    def submit(self, **answer):
        from phybench.robot_free.isolation import dispatch, public_tools
        review = {'status': 'questioned' if self.questioned else 'consistent', 'readings': self.questioned}
        return checked(dispatch(public_tools(self.lab), {'name': 'submit', 'args': [],
                       'kwargs': {**answer, 'observation_review': review}}))
