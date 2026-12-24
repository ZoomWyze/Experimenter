"""Bounded arithmetic model answers. No Python eval, imports or object access.

All constants and function bodies are supplied by the answer. Numerical helpers
are general mathematics and never read the experiment, truth or task identity.
"""
from __future__ import annotations

import ast
import math
import operator
import numpy as np
from scipy.linalg import expm


class ModelError(ValueError):
    pass


MAX_ARRAY = 16384
MAX_VISITS = 2_000_000
BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
          ast.Div: operator.truediv, ast.Pow: operator.pow, ast.MatMult: operator.matmul,
          ast.Mod: operator.mod, ast.FloorDiv: operator.floordiv}
COMPARE = {ast.Lt: operator.lt, ast.LtE: operator.le, ast.Gt: operator.gt,
           ast.GtE: operator.ge, ast.Eq: operator.eq, ast.NotEq: operator.ne}


def finite(value):
    if callable(value):
        return value
    if isinstance(value,(int,float,complex,np.number)):
        if not (math.isfinite(value.real) and math.isfinite(value.imag)):
            raise ModelError('Model arithmetic must remain finite and bounded.')
        return value
    array = np.asarray(value)
    if array.size > MAX_ARRAY or array.dtype.kind not in 'biufc' or not np.all(np.isfinite(array)):
        raise ModelError('Model arithmetic must remain finite and bounded.')
    return value


def bounded_shape(shape):
    if math.prod(shape)>MAX_ARRAY:
        raise ModelError('Array result exceeds the arithmetic size limit.')


def binary(op,left,right):
    """Check result allocation before performing supplied array arithmetic."""
    if isinstance(left,(int,float,complex,np.number)) and isinstance(right,(int,float,complex,np.number)):
        if isinstance(op,ast.Pow):
            if abs(right)>64:raise ModelError('Exponent outside arithmetic limit.')
            left=complex(left) if isinstance(left,complex) else float(left)
        return finite(BINARY[type(op)](left,right))
    a,b=np.asarray(left),np.asarray(right)
    if isinstance(op,ast.MatMult):
        if a.ndim>2 or b.ndim>2 or not a.ndim or not b.ndim:
            raise ModelError('Matrix products support vectors and matrices only.')
        shape=(a.shape[0],b.shape[-1]) if a.ndim==b.ndim==2 else (max(a.size,b.size),)
        bounded_shape(shape)
    else:
        bounded_shape(np.broadcast_shapes(a.shape,b.shape))
    if isinstance(op,ast.Pow):
        if b.size and np.max(np.abs(b))>64:
            raise ModelError('Exponent outside arithmetic limit.')
        # Python arbitrary-precision integer powers must not bypass the bound.
        return finite(np.power(a.astype(complex if np.iscomplexobj(a) else float),b))
    return finite(BINARY[type(op)](a,b))


def _join(values,axis=0,*,stack=False):
    if sum(np.asarray(v).size for v in values)>MAX_ARRAY:
        raise ModelError('Joined array exceeds the arithmetic size limit.')
    return (np.stack if stack else np.concatenate)(values,axis=int(axis))


def _where(condition,a,b):
    bounded_shape(np.broadcast_shapes(np.shape(condition),np.shape(a),np.shape(b)))
    return np.where(condition,a,b)


def _broadcast_call(fn,*values):
    bounded_shape(np.broadcast_shapes(*(np.shape(v) for v in values)))
    return fn(*values)


def _extreme(reduction, pairwise, *values):
    """One array reduces; multiple arguments compare elementwise, never axes."""
    if not values:
        raise ModelError('min/max require at least one argument.')
    if len(values) == 1:
        return finite(reduction(values[0]))
    bounded_shape(np.broadcast_shapes(*(np.shape(value) for value in values)))
    result = values[0]
    for value in values[1:]:
        result = pairwise(result, value)
    return finite(result)


class Program:
    def __init__(self, model, variables):
        if not isinstance(model, dict) or set(model) - {'constants', 'steps', 'outputs'}:
            raise ModelError('Use constants, steps and outputs only.')
        constants = model.get('constants', {})
        steps = model.get('steps', [])
        outputs = model.get('outputs')
        if (not isinstance(constants, dict) or len(constants) > 64 or
                not isinstance(steps, list) or len(steps) > 64 or
                not isinstance(outputs, dict) or not outputs or len(outputs) > 16):
            raise ModelError('Invalid model size or output dictionary.')
        self.variables = set(variables)
        self.constants = {}
        for name, value in constants.items():
            self._name(name)
            if name in self.variables:raise ModelError('A constant cannot shadow an input.')
            finite(value)
            self.constants[name] = np.asarray(value) if isinstance(value, list) else value
        self.steps = []
        names = set(self.constants) | self.variables
        for step in steps:
            if not isinstance(step, dict) or set(step) != {'name', 'expression'}:
                raise ModelError('Each step requires name and expression.')
            name = step['name']; self._name(name)
            if name in names:
                raise ModelError('Model names must be unique.')
            expression=self._parse(step['expression'])
            self._known_names(expression,names)
            self.steps.append((name, expression))
            names.add(name)
        self.outputs = {name: self._parse(text) for name, text in outputs.items()}
        for expression in self.outputs.values():self._known_names(expression,names)
        self.visits = 0

    @staticmethod
    def _known_names(node,names):
        if isinstance(node,ast.Name) and node.id not in names and node.id not in FUNCTIONS and node.id not in ('pi','e'):
            raise ModelError('Use only inputs, constants, functions and earlier steps.')
        if isinstance(node,ast.Lambda):
            args=[a.arg for a in node.args.args]
            if len(set(args))!=len(args) or any(a.startswith('_') for a in args):raise ModelError('Invalid lambda arguments.')
            Program._known_names(node.body,names|set(args))
        else:
            for child in ast.iter_child_nodes(node):Program._known_names(child,names)

    @staticmethod
    def _name(name):
        if (not isinstance(name, str) or not name.isidentifier() or name.startswith('_')
                or name in {'pi', 'e'} or name in FUNCTIONS):
            raise ModelError('Invalid or reserved model name.')

    @staticmethod
    def _parse(text):
        if not isinstance(text, str) or len(text) > 12000:
            raise ModelError('An expression must be a bounded string.')
        try:
            tree = ast.parse(text, mode='eval')
        except (SyntaxError, RecursionError) as exc:
            raise ModelError('Invalid arithmetic expression.') from exc
        allowed = (ast.Expression, ast.Constant, ast.Name, ast.Load, ast.List, ast.Tuple,
                   ast.BinOp, ast.UnaryOp, ast.UAdd, ast.USub, ast.Not, ast.Call,
                   ast.Subscript, ast.Slice, ast.IfExp, ast.Compare, ast.BoolOp,
                   ast.And, ast.Or, ast.Lambda, ast.arguments, ast.arg,
                   *BINARY, *COMPARE)
        nodes = list(ast.walk(tree))
        if len(nodes) > 4096 or any(not isinstance(n, allowed) for n in nodes):
            raise ModelError('Only arithmetic, indexing and bounded numerical functions are allowed.')
        for n in nodes:
            if isinstance(n, ast.Constant) and (type(n.value) not in (int, float, complex, bool) or abs(n.value) > 1e100):
                raise ModelError('Only finite numeric literals are allowed.')
            if isinstance(n, ast.Name) and n.id.startswith('_'):
                raise ModelError('Private names are unavailable.')
            if isinstance(n, ast.Lambda) and (n.args.defaults or n.args.kw_defaults or
                    n.args.vararg or n.args.kwarg or n.args.kwonlyargs or n.args.posonlyargs):
                raise ModelError('Lambdas use positional arguments without defaults.')
        return tree.body

    def run(self, variables):
        if set(variables) != self.variables:
            raise ModelError('The model input variables do not match the contract.')
        self.visits = 0
        env = {**FUNCTIONS, 'pi': math.pi, 'e': math.e, **self.constants,
               **{k: np.asarray(v) if isinstance(v, list) else v for k, v in variables.items()}}
        for name, expression in self.steps:
            env[name] = finite(self._node(expression, env))
        return {name: finite(self._node(node, env)) for name, node in self.outputs.items()}

    def _node(self, node, env):
        self.visits += 1
        if self.visits > MAX_VISITS:
            raise ModelError('Model arithmetic budget exceeded.')
        if isinstance(node, ast.Constant): return node.value
        if isinstance(node, ast.Name):
            if node.id not in env: raise ModelError('Unknown arithmetic name.')
            return env[node.id]
        if isinstance(node, (ast.List, ast.Tuple)):
            values=[self._node(n, env) for n in node.elts]
            if sum(np.asarray(v).size for v in values)>MAX_ARRAY:
                raise ModelError('Array literal exceeds the arithmetic size limit.')
            try:return finite(np.asarray(values))
            except ValueError:
                # A list of differently sized arrays is a valid immediate
                # concatenate input, but cannot be a model output/constant.
                if all(isinstance(v,(list,np.ndarray)) for v in values):return values
                raise ModelError('Ragged numeric array.')
        if isinstance(node, ast.BinOp):
            left = self._node(node.left, env); right = self._node(node.right, env)
            return binary(node.op,left,right)
        if isinstance(node, ast.UnaryOp):
            value = self._node(node.operand, env)
            return finite(-value if isinstance(node.op, ast.USub) else
                          not bool(value) if isinstance(node.op, ast.Not) else value)
        if isinstance(node, ast.Subscript):
            value = self._node(node.value, env)
            if not isinstance(value, np.ndarray):value=np.asarray(value)
            def index(n):
                if isinstance(n, ast.Tuple):return tuple(index(v) for v in n.elts)
                if isinstance(n, ast.Slice):return slice(*(None if v is None else int(self._node(v, env)) for v in (n.lower,n.upper,n.step)))
                return int(self._node(n, env))
            return finite(value[index(node.slice)])
        if isinstance(node, ast.IfExp):
            return self._node(node.body if bool(self._node(node.test, env)) else node.orelse, env)
        if isinstance(node, ast.Compare):
            left = self._node(node.left, env)
            result = True
            for op, rhs in zip(node.ops, node.comparators):
                right=self._node(rhs,env)
                comparison=_broadcast_call(COMPARE[type(op)],left,right)
                result=_broadcast_call(np.logical_and,result,comparison);left=right
            return result
        if isinstance(node, ast.BoolOp):
            for index, expression in enumerate(node.values):
                value = self._node(expression, env)
                if index == len(node.values) - 1:
                    return value
                if isinstance(node.op, ast.And) and not bool(value):
                    return value
                if isinstance(node.op, ast.Or) and bool(value):
                    return value
        if isinstance(node, ast.Lambda):
            names=[a.arg for a in node.args.args]
            captured=dict(env)
            def function(*args):
                if len(args)!=len(names):raise ModelError('Wrong lambda argument count.')
                return self._node(node.body,{**captured,**dict(zip(names,args))})
            return function
        if isinstance(node, ast.Call):
            if node.keywords:raise ModelError('Use positional numerical arguments.')
            fn=self._node(node.func,env)
            if not callable(fn):raise ModelError('Not a numerical function.')
            return finite(fn(*(self._node(v,env) for v in node.args)))
        raise ModelError('Unsupported arithmetic.')


def _fold(fn, initial, values):
    values=np.asarray(values)
    if len(values)>512:raise ModelError('Fold accepts at most 512 rows.')
    state=initial
    for value in values:state=finite(fn(state,value))
    return state


def _root(fn, low, high):
    low=float(low);high=float(high);fl=float(fn(low));fh=float(fn(high))
    if not math.isfinite(fl+fh) or high<=low or fl*fh>0:raise ModelError('Root must be bracketed.')
    for _ in range(64):
        mid=(low+high)/2;fm=float(fn(mid))
        if not math.isfinite(fm):raise ModelError('Nonfinite root residual.')
        if fm==0:return mid
        if fl*fm<=0:high=mid
        else:low=mid;fl=fm
    return (low+high)/2


def _integrate(fn, initial, duration, count):
    count=int(count)
    if not 1<=count<=512 or not 0<=duration<=3600:raise ModelError('Integration size outside limits.')
    state=np.asarray(initial,dtype=float);dt=duration/count
    def derivative(t,y):
        value=np.asarray(fn(t,y))
        if value.shape!=state.shape:raise ModelError('Derivative shape must match the integrated state.')
        return finite(value)
    for i in range(count):
        t=i*dt;k1=derivative(t,state);k2=derivative(t+dt/2,state+dt*k1/2)
        k3=derivative(t+dt/2,state+dt*k2/2);k4=derivative(t+dt,state+dt*k3)
        state=finite(state+dt*(k1+2*k2+2*k3+k4)/6)
    return state


def _expm(value):
    value=np.asarray(value)
    if value.ndim!=2 or value.shape[0]!=value.shape[1] or len(value)>16:raise ModelError('Matrix exponential requires a square matrix of size <=16.')
    return expm(value)


def _linspace(low,high,count):
    count=int(count)
    if not 1<=count<=512:raise ModelError('Grid size outside arithmetic limits.')
    return np.linspace(low,high,count)


FUNCTIONS=dict(abs=np.abs,sqrt=np.sqrt,exp=np.exp,expm1=np.expm1,log=np.log,ceil=np.ceil,floor=np.floor,
    log10=np.log10,sin=np.sin,cos=np.cos,tan=np.tan,tanh=np.tanh,atan=np.arctan,
    atan2=lambda a,b: _broadcast_call(np.arctan2,a,b),sinc=np.sinc,real=np.real,imag=np.imag,conj=np.conj,
    sum=np.sum,min=lambda *values: _extreme(np.min,np.minimum,*values),
    max=lambda *values: _extreme(np.max,np.maximum,*values),
    clip=lambda x,a,b: _broadcast_call(np.clip,x,a,b),where=_where,
    dot=lambda a,b: binary(ast.MatMult(),a,b),
    transpose=np.transpose,solve=np.linalg.solve,matrix_exp=_expm,
    fold=_fold,root=_root,integrate=_integrate,linspace=_linspace,
    concatenate=_join,stack=lambda values,axis=0: _join(values,axis,stack=True),
    argsort=np.argsort,sort=np.sort)

LANGUAGE_HELP = (
    'A response_model is a JSON object with constants (numeric scalars/arrays), '
    'steps (up to 64 objects with name and expression), and outputs (named arithmetic expressions). '
    'Expressions use only declared input names, constants and earlier step names; + - * / ** @ %, '
    'numeric/complex literals, lists, array indexing/slices, comparisons and conditional expressions. '
    'Steps execute in listed order and every step must be finite, even if its name is not used by an output. '
    'A conditional expression (a if condition else b) evaluates only its selected branch. '
    'and/or short-circuit and return the selected operand; not returns a boolean. '
    'min/max with one array return its overall minimum/maximum; with multiple arguments they compare '
    'scalars or broadcast-compatible arrays elementwise. They do not accept an axis argument. '
    'Functions: abs,sqrt,exp,expm1,log,log10,ceil,floor,sin,cos,tan,tanh,atan,atan2,sinc (sin(pi*x)/(pi*x)), '
    'real,imag,conj,sum,min,max,clip,where,dot,transpose,solve,matrix_exp,linspace,concatenate,stack,argsort,sort. pi and e are constants. '
    'Lambda expressions may be used with fold(fn,state,rows), root(fn,low,high) or '
    'integrate(fn,initial,duration,count). fold updates state once per row; root uses a '
    'bracketed scalar bisection; integrate uses RK4 with fn(time,state), 1..512 steps. '
    'All numerical methods use only your supplied expressions and numbers. No apparatus, '
    'fitting, specimen access, imports, attributes, files or Python execution is available. '
    'Arrays have at most 16384 elements; expressions at most 4096 syntax nodes; arithmetic '
    'evaluation is bounded. Return finite real values with the specified output shapes and units. '
    'Constants/functions in this language do not prescribe the scientific relationship.'
)
