"""Bounded scientific arithmetic over explicit user inputs, without lab access.

This is an expression interpreter, not Python execution. No variables persist
between requests. It neither obtains measurements nor chooses a scientific model.
"""
import ast
import copy
import math
import operator
import re

import numpy as np


MAX_ELEMENTS = 4096
MAX_STEPS = 24
MAX_AXIS = 128
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,31}\Z")
DESCRIPTION = (
    "Scientific calculator using only supplied numbers. calculate(steps), 1..24 "
    "named expressions evaluated in order, no saved state. Each step has name and "
    "expression. Expressions support numbers, rectangular lists, prior step names, "
    "+ - * / ** @, indexing/slices, pi, and abs,sqrt,exp,log,log10,sin,cos,tan,"
    "sum,mean,min,max,clip,dot,transpose,stack,concat,solve,lstsq. min/max/sum "
    "reduce an array; stack/concat take one list of arrays. solve(A,b) solves a "
    "square linear system; lstsq(A,b) solves only the supplied linear system. "
    "No imports, attributes, loops, specimen access, automatic nonlinear fitting "
    "or measurements. Finite arrays only: at most 4096 elements and 128 per axis. "
    "The whole calculation costs one tool request and creates no evidence."
)


def _numeric(value):
    try:
        a = np.asarray(value)
        if a.dtype.kind not in 'iuf' or a.ndim > 2 or a.size > MAX_ELEMENTS:
            raise ValueError
        if any(n > MAX_AXIS for n in a.shape) or not np.all(np.isfinite(a)):
            raise ValueError
        return a.astype(float)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError('use finite numbers or rectangular numeric arrays within calculator limits') from exc


def _linear(a, b, least_squares=False):
    a, b = _numeric(a), _numeric(b)
    if a.ndim != 2 or b.ndim not in (1, 2) or a.shape[0] != b.shape[0]:
        raise ValueError('linear system requires a matrix and matching right-hand side')
    if not least_squares and a.shape[0] != a.shape[1]:
        raise ValueError('solve requires a square matrix')
    try:
        if least_squares:
            answer, _, rank, _ = np.linalg.lstsq(a, b, rcond=None)
            if rank < a.shape[1]:
                raise ValueError('linear system does not identify every column')
            return answer
        return np.linalg.solve(a, b)
    except np.linalg.LinAlgError as exc:
        raise ValueError('singular or invalid linear system') from exc


FUNCTIONS = {
    'abs': np.abs, 'sqrt': np.sqrt, 'exp': np.exp, 'log': np.log,
    'log10': np.log10, 'sin': np.sin, 'cos': np.cos, 'tan': np.tan,
    'sum': np.sum, 'mean': np.mean, 'min': np.min, 'max': np.max,
    'clip': np.clip, 'dot': np.dot, 'transpose': np.transpose,
    'stack': np.stack, 'concat': np.concatenate,
    'solve': _linear, 'lstsq': lambda a, b: _linear(a, b, True),
}
BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.Div: operator.truediv, ast.Pow: operator.pow, ast.MatMult: operator.matmul}


def _index(node):
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        value = _index(node.operand)
        if isinstance(value, int):
            return -value
    if isinstance(node, ast.Slice):
        return slice(*(_index(x) if x is not None else None
                       for x in (node.lower, node.upper, node.step)))
    if isinstance(node, ast.Tuple):
        return tuple(_index(x) for x in node.elts)
    raise ValueError('indices must be integer constants or slices')


def _evaluate(node, values, depth=0):
    if depth > 24:
        raise ValueError('expression nesting limit exceeded')
    ev = lambda x: _evaluate(x, values, depth + 1)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        result = node.value
    elif isinstance(node, ast.Name) and node.id in values:
        result = values[node.id]
    elif isinstance(node, ast.List):
        result = [ev(x) for x in node.elts]
    elif isinstance(node, ast.BinOp) and type(node.op) in BINARY:
        left, right = ev(node.left), ev(node.right)
        # Validate broadcast size before NumPy can allocate an oversized result.
        if not isinstance(node.op, ast.MatMult):
            shape = np.broadcast_shapes(np.shape(left), np.shape(right))
            if math.prod(shape) > MAX_ELEMENTS:
                raise ValueError('array result exceeds calculator limits')
        result = BINARY[type(node.op)](left, right)
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        result = -ev(node.operand) if isinstance(node.op, ast.USub) else ev(node.operand)
    elif isinstance(node, ast.Subscript):
        result = ev(node.value)[_index(node.slice)]
    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
          and node.func.id in FUNCTIONS and not node.keywords):
        result = FUNCTIONS[node.func.id](*(ev(x) for x in node.args))
    else:
        raise ValueError('unsupported calculator expression')
    return _numeric(result)


def calculate(steps):
    """Return finite JSON values. There is deliberately no lab argument."""
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise ValueError('steps must contain 1 to 24 named expressions')
    values = {'pi': np.asarray(math.pi)}
    results = []
    for step in steps:
        if not isinstance(step, dict) or set(step) != {'name', 'expression'}:
            raise ValueError('each step requires name and expression only')
        name, expression = step['name'], step['expression']
        if (not isinstance(name, str) or not NAME.fullmatch(name)
                or name in values or name in FUNCTIONS):
            raise ValueError('use a unique calculator name, not a function or constant')
        if not isinstance(expression, str) or not 1 <= len(expression) <= 4096:
            raise ValueError('expression must contain 1 to 4096 characters')
        try:
            tree = ast.parse(expression, mode='eval')
            if sum(1 for _ in ast.walk(tree)) > 1024:
                raise ValueError('expression size limit exceeded')
            with np.errstate(over='raise', invalid='raise', divide='raise', under='ignore'):
                value = _evaluate(tree.body, values)
        except (SyntaxError, TypeError, IndexError, FloatingPointError, OverflowError,
                ZeroDivisionError, RecursionError) as exc:
            raise ValueError('invalid calculator expression or nonfinite result') from exc
        values[name] = value
        results.append({'name': name, 'value': value.tolist()})
    return {'results': results, 'source': 'user-supplied arithmetic; not instrument measurements'}


class CalculationTools:
    """Opt-in lab methods; each invocation consumes the normal request budget."""

    def calculate(self, steps):
        return self._operation('calculate', {'steps': steps}, lambda: calculate(steps))

    def calculate_candidates(self, candidates):
        def action():
            if not isinstance(candidates, list) or not 1 <= len(candidates) <= 8:
                raise ValueError('supply 1 to 8 explicit candidates')
            outputs = []
            for candidate in candidates:
                if not isinstance(candidate, dict):
                    raise ValueError('each candidate must be an object')
                try:
                    outputs.append(self.candidate_response(**candidate))
                except TypeError as exc:
                    raise ValueError('candidate fields must match calculate_response') from exc
            return {'candidates': outputs,
                    'source': 'explicit candidate forward calculations; no specimen access or selection'}
        return self._operation('calculate_candidates', {'candidates': candidates}, action)


def calculator_schema():
    from phybench.studio.contracts import function_schema
    return function_schema('calculate', DESCRIPTION, {
        'steps': {'type': 'array', 'minItems': 1, 'maxItems': MAX_STEPS,
                  'items': {'type': 'object', 'properties': {
                      'name': {'type': 'string'}, 'expression': {'type': 'string'}},
                      'required': ['name', 'expression'], 'additionalProperties': False}}}, ('steps',))


def candidates_schema(single):
    from phybench.studio.contracts import function_schema
    parameters = copy.deepcopy(single['parameters'])
    parameters['properties'].pop('decision_summary', None)
    parameters['required'] = [n for n in parameters.get('required', []) if n != 'decision_summary']
    return function_schema('calculate_candidates',
        'Evaluate 1..8 explicit calculate_response argument objects in order. '
        'Pure forward calculations only; no specimen access, fit or best-candidate '
        'selection. All candidates must be supplied. One calculator request; no evidence.',
        {'candidates': {'type': 'array', 'minItems': 1, 'maxItems': 8,
                        'items': parameters}}, ('candidates',))
