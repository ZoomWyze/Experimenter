"""Bounded, stateless arithmetic on explicitly supplied data only."""
from __future__ import annotations

from phybench_v2.core.arithmetic import calculate

from phybench.core.array_program import ARRAY_HELP
from phybench.core.response_expression import LANGUAGE_HELP


HELP = (LANGUAGE_HELP.replace('No apparatus, fitting, specimen access',
                              'No apparatus or specimen access') + ' ' + ARRAY_HELP)


def calculate_schema():
    from phybench.studio.contracts import function_schema
    return function_schema(
        'calculate', 'Evaluate a user-supplied bounded arithmetic program. See help. '
        'No experiment readings or state are accessed.',
        {'program': {'type': 'object', 'properties': {
            'constants': {'type': 'object', 'additionalProperties': True},
            'steps': {'type': 'array', 'maxItems': 64, 'items': {
                'type': 'object', 'properties': {'name': {'type': 'string'},
                                                 'expression': {'type': 'string', 'maxLength': 12000}},
                'required': ['name', 'expression'], 'additionalProperties': False}},
            'outputs': {'type': 'object', 'additionalProperties': {'type': 'string'}}},
            'required': ['outputs'], 'additionalProperties': False}}, ('program',))


class UserArithmetic:
    """The only operation with lab access is the normal request accounting wrapper."""
    def calculate(self, program):
        def action():
            return calculate(program)

        if hasattr(self, '_operation'):
            return self._operation('calculate', {'program': program}, action)
        from phybench.agent.protocol import ToolResult
        self._call('calculate', {'program': program})
        if self._submitted_answer is not None:
            return self._result('calculate', ToolResult(False, 'the submitted experiment is closed'))
        try:
            return self._result('calculate', ToolResult(True, 'operation completed', action()))
        except ValueError as exc:
            return self._result('calculate', ToolResult(False, str(exc)))
