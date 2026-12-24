"""Current registered developer references, with one public final submission.

These are known-family inverse solvers. Visual runs use displayed instrument
values through the explicitly privileged CPU oracle, never physical truth.
Historical prediction calls are local calculations, not candidate tools.
"""
from __future__ import annotations

import copy
import functools
import inspect


class ReferenceSession:
    def __init__(self, lab):
        self.lab = lab
        self.draft = None
        self.local_claim = {}

    def __getattr__(self, name):
        if name in ('truth', 'evaluation_truth', '_model'):
            raise AttributeError('Reference inference cannot read hidden truth')
        if name in ('commit_prediction', 'record_prediction', 'commit_diagnosis', 'record_diagnosis'):
            def note(*args, **kwargs):
                self.local_claim.update(copy.deepcopy(kwargs))
                return {'success': True, 'message': 'Developer-local calculation', 'observation': {'readings': []}}
            return note
        if name == 'calculate_response':
            calculate = getattr(self.lab, '_reference_calculate_response', None)
            if callable(calculate):
                return calculate
        return getattr(self.lab, name)

    def __setattr__(self, name, value):
        if name in ('lab', 'draft', 'local_claim'):
            object.__setattr__(self, name, value)
        else:
            setattr(self.lab, name, value)

    @property
    def submitted_answer(self):
        return copy.deepcopy(self.draft)

    def submit(self, *args, **kwargs):
        # Capture the fitted draft before any irreversible submission. Additional
        # calibration then remains within the same live experiment and budget.
        signature = inspect.signature(self.lab.submit)
        report = {k: kwargs.pop(k) for k in ('measurement_assessment', 'observation_review') if k in kwargs}
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        self.draft = {}
        for key, value in bound.arguments.items():
            if signature.parameters[key].kind == inspect.Parameter.VAR_KEYWORD:
                self.draft.update(copy.deepcopy(value))
            else:
                self.draft[key] = copy.deepcopy(value)
        self.draft.update(report)
        for key, value in self.local_claim.items():
            if self.draft.get(key) is None:
                self.draft[key] = value
        return {'success': True, 'message': 'Fitted draft retained locally', 'observation': {'submitted': False, 'readings': []}}


def current_reference(solver):
    """Migrate a task-owned acquisition strategy to the current final contract."""
    @functools.wraps(solver)
    def solve(lab, *args, **kwargs):
        from phybench.core.discovery_contract import enabled
        from phybench.robot_free.isolation import dispatch, public_tools
        from .reference_review import observation_review
        session = ReferenceSession(lab)
        returned = solver(session, *args, **kwargs)
        if session.draft is None:
            # Explicit submit=False remains a development-only fit operation.
            return returned
        draft = session.draft
        if enabled(lab.task_id):
            from .reference_estimation import estimated
            answer = {'response_model': estimated(lab.task_id, draft, session)}
        else:
            signature = inspect.signature(lab.submit)
            accepts_extra = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in signature.parameters.values())
            answer = {k: v for k, v in draft.items() if accepts_extra or k in signature.parameters}
            answer.pop('measurement_assessment', None)
            answer.pop('observation_review', None)
        review_draft = {**draft, **({'response_model': answer['response_model']} if 'response_model' in answer else {})}
        answer['observation_review'] = observation_review(lab, review_draft)
        from phybench.studio.catalog import get_task_config
        schema = next(t for t in get_task_config(lab.task_id).tools if t['name'] == 'submit')['parameters']
        # Project fitted drafts onto the actual published schema, including the
        # same public purpose note consumed by Studio before tool dispatch.
        answer = {k: v for k, v in answer.items() if k in schema['properties']
                  and (v is not None or k in schema.get('required', []))}
        from phybench.core.public_diagnosis import answer as public_answer
        answer=public_answer(lab.task_id,answer)
        answer['decision_summary'] = 'Submit the fitted scientific result and observation review.'
        lab._reference_public_submission = copy.deepcopy(answer)
        call_arguments = dict(answer)
        call_arguments.pop('decision_summary', None)
        result = dispatch(public_tools(lab), {'name': 'submit', 'args': [], 'kwargs': call_arguments})
        if not result.get('success'):
            raise RuntimeError('Current public reference submission rejected: ' + str(result))
        return lab.submitted_answer
    solve.reference_protocol = 'current-public-submit-v1'
    solve.reference_kind = 'known-family display inversion; visual CPU oracle'
    return solve
