"""Opt-in bounded array arithmetic, isolated from legacy response contracts.

Only arithmetic ASTs accepted by response_expression are executed. No Python
source, imports, files, attributes, apparatus or task-specific inference here.
"""
from __future__ import annotations

import ast
import math
import numpy as np
from scipy.optimize import minimize as scipy_minimize, least_squares as scipy_least_squares

from .response_expression import Program, FUNCTIONS, ModelError, finite, MAX_ARRAY


def _integers(values, *, count=None):
    a = np.asarray(values)
    if a.ndim != 1 or (count is not None and len(a) != count) or a.dtype.kind not in "iuf" or not np.isfinite(a).all() or np.any(a != np.floor(a)):
        raise ModelError("Use a vector of finite integer dimensions.")
    return tuple(int(v) for v in a)


def _shape(shape):
    dimensions = _integers(shape)
    if not 1 <= len(dimensions) <= 4 or min(dimensions) < 1 or math.prod(dimensions) > MAX_ARRAY:
        raise ModelError("Array shape exceeds the declared arithmetic limit.")
    return dimensions


def _fft(value, shape=None, *, inverse=False):
    a = np.asarray(value)
    if not 2 <= a.ndim <= 4:
        raise ModelError("Fourier arrays require two to four dimensions.")
    s = a.shape[-2:] if shape is None else _shape(shape)
    if len(s) != 2 or math.prod((*a.shape[:-2], *s)) > MAX_ARRAY:
        raise ModelError("Fourier output exceeds the declared array limit.")
    return (np.fft.ifft2 if inverse else np.fft.fft2)(a, s=s, norm="ortho")


def _kron(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if max(a.ndim, b.ndim) > 2 or a.size*b.size > MAX_ARRAY:
        raise ModelError("Tensor product exceeds the declared array limit.")
    return np.kron(a, b)


def _put(array, indices, values):
    """Functional flat scatter; never mutates constants or an input image."""
    result = np.array(array, dtype=np.result_type(np.asarray(array), np.asarray(values)), copy=True, order="C")
    ix = _integers(indices)
    if ix and (min(ix) < 0 or max(ix) >= result.size):
        raise ModelError("Scatter index outside the supplied array.")
    result.ravel()[list(ix)] = values
    return result


def _scatter_add(array, indices, values):
    result = np.array(array, dtype=np.result_type(np.asarray(array), np.asarray(values)), copy=True, order="C")
    ix = _integers(np.asarray(indices).ravel())
    v = np.asarray(values).ravel()
    if len(ix) != len(v) or len(ix) > MAX_ARRAY or (ix and (min(ix) < 0 or max(ix) >= result.size)):
        raise ModelError("Scatter inputs must address the supplied array.")
    np.add.at(result.ravel(), list(ix), v)
    return result


def _take(array, indices, axis=0):
    a = np.asarray(array)
    ix = np.asarray(indices)
    if ix.dtype.kind not in "iuf" or not np.isfinite(ix).all() or np.any(ix != np.floor(ix)):
        raise ModelError("Gather requires finite integer indices.")
    axis = int(axis)
    if not -a.ndim <= axis < a.ndim or ix.size*max(1, a.size//a.shape[axis]) > MAX_ARRAY:
        raise ModelError("Gather exceeds the supplied array or output bound.")
    if ix.size and (ix.min() < 0 or ix.max() >= a.shape[axis]):
        raise ModelError("Gather index outside supplied array.")
    return np.take(a, ix.astype(int), axis=axis)


def _batch_product(a, b):
    a, b = np.asarray(a), np.asarray(b)
    if min(a.ndim, b.ndim) < 2 or max(a.ndim, b.ndim) > 4:
        raise ModelError("Batched products require arrays of matrices.")
    shape = (*np.broadcast_shapes(a.shape[:-2], b.shape[:-2]), a.shape[-2], b.shape[-1])
    if a.shape[-1] != b.shape[-2] or math.prod(shape) > MAX_ARRAY:
        raise ModelError("Batched product exceeds the arithmetic bound.")
    return np.matmul(a, b)


def _batch_expm(a):
    from scipy.linalg import expm
    a = np.asarray(a)
    if a.ndim not in (2, 3) or a.shape[-1] != a.shape[-2] or a.shape[-1] > 16 or a.size > MAX_ARRAY:
        raise ModelError("Batched exponential requires square matrices of size at most sixteen.")
    if a.ndim == 2:
        return expm(a)
    return np.stack([expm(matrix) for matrix in a])


def _optimizer_inputs(initial, bounds, iterations):
    x = np.asarray(initial, dtype=float)
    b = np.asarray(bounds, dtype=float)
    if x.ndim != 1 or not 1 <= x.size <= 1024 or b.shape != (x.size, 2) or not np.isfinite(x).all() or not np.isfinite(b).all() or np.any(b[:, 0] > b[:, 1]) or np.any(x < b[:, 0]) or np.any(x > b[:, 1]):
        raise ModelError("Use a finite initial vector and one lower/upper pair per element.")
    if isinstance(iterations, bool) or not np.isscalar(iterations) or int(iterations) != iterations or not 1 <= int(iterations) <= 256:
        raise ModelError("Optimization iterations must be an integer within 1..256.")
    return x, b, int(iterations)


def _minimize(objective, initial, bounds, iterations, gradient=None):
    x, b, limit = _optimizer_inputs(initial, bounds, iterations)
    if not callable(objective) or (gradient is not None and not callable(gradient)):
        raise ModelError("Optimization requires supplied arithmetic lambda functions.")
    def value(v):
        y = np.asarray(finite(objective(v)))
        if y.shape != () or np.iscomplexobj(y):
            raise ModelError("The objective must return one finite real scalar.")
        return float(y)
    def jac(v):
        y = np.asarray(finite(gradient(v)))
        if y.shape != x.shape or np.iscomplexobj(y):
            raise ModelError("The gradient must match the real initial vector.")
        return y
    result = scipy_minimize(value, x, jac=jac if gradient else None, bounds=b.tolist(),
                            method="L-BFGS-B", options={"maxiter": limit, "maxfun": 20000})
    return finite(result.x)


def _least_squares(residual, initial, bounds, iterations):
    x, b, limit = _optimizer_inputs(initial, bounds, iterations)
    if np.any(b[:, 0] == b[:, 1]):
        raise ModelError("Least-squares bounds must have distinct lower and upper values.")
    if not callable(residual):
        raise ModelError("Least squares requires a supplied arithmetic lambda.")
    def fun(v):
        y = np.asarray(finite(residual(v)))
        if y.ndim != 1 or not 1 <= y.size <= MAX_ARRAY or np.iscomplexobj(y):
            raise ModelError("Residuals must be a finite real vector.")
        return y
    return finite(scipy_least_squares(fun, x, bounds=(b[:, 0], b[:, 1]), max_nfev=limit).x)


def _ode_rk4(rhs, y0, t_grid):
    if not callable(rhs):
        raise ModelError("ODE integration requires a supplied arithmetic lambda rhs(t, y).")
    y = np.asarray(finite(y0), dtype=float)
    t = np.asarray(finite(t_grid), dtype=float)
    if y.ndim != 1 or not 1 <= y.size <= 64 or np.iscomplexobj(y):
        raise ModelError("Initial state y0 must be a real vector of length 1..64.")
    if t.ndim != 1 or not 2 <= t.size <= 256 or np.iscomplexobj(t) or np.any(np.diff(t) < 0):
        raise ModelError("Time grid must be a non-decreasing real vector of length 2..256.")
    trajectory = np.empty((t.size, y.size), dtype=float)
    trajectory[0] = y
    for i in range(t.size - 1):
        ti = float(t[i])
        dt = float(t[i + 1] - t[i])
        if dt == 0.0:
            trajectory[i + 1] = y
            continue
        k1 = np.asarray(finite(rhs(ti, y)), dtype=float)
        if k1.shape != y.shape or np.iscomplexobj(k1):
            raise ModelError("ODE rhs(t, y) must return a real vector matching y0.")
        k2 = np.asarray(finite(rhs(ti + 0.5 * dt, y + 0.5 * dt * k1)), dtype=float)
        k3 = np.asarray(finite(rhs(ti + 0.5 * dt, y + 0.5 * dt * k2)), dtype=float)
        k4 = np.asarray(finite(rhs(ti + dt, y + dt * k3)), dtype=float)
        y = np.asarray(finite(y + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)), dtype=float)
        trajectory[i + 1] = y
    return finite(trajectory)


def _eigvalsh(matrix):
    a = np.asarray(finite(matrix))
    if a.ndim != 2 or a.shape[0] != a.shape[1] or not 1 <= a.shape[0] <= 64:
        raise ModelError("eigvalsh requires a square matrix of size 1..64.")
    return finite(np.linalg.eigvalsh(a))


ARRAY_FUNCTIONS = {**FUNCTIONS, "fft2": _fft, "ifft2": lambda x, s=None: _fft(x, s, inverse=True),
                   "reshape": lambda x, s: np.reshape(x, _shape(s)),
                   "zeros": lambda s: np.zeros(_shape(s)), "ones": lambda s: np.ones(_shape(s)),
                   "kron": _kron, "put": _put, "scatter_add": _scatter_add,
                   "take": _take, "cumsum": np.cumsum, "batch_matmul": _batch_product,
                   "batch_matrix_exp": _batch_expm, "ode_rk4": _ode_rk4, "eigvalsh": _eigvalsh,
                   "minimize": _minimize, "least_squares": _least_squares}

ARRAY_HELP = (
    "A program uses constants, ordered steps and outputs in the bounded arithmetic language. "
    "Additional functions: fft2(a,[rows,cols]) and ifft2 with orthonormal normalization on the last "
    "two axes; reshape(a,shape), zeros(shape), ones(shape), kron(a,b), put(a,flat_indices,values). "
    "put and scatter_add(a,indices,values) return copies. take(a,indices,axis) gathers supplied "
    "integer positions; cumsum(a,axis), batch_matmul(a,b), batch_matrix_exp(a) and eigvalsh(a) "
    "support bounded array computations. ode_rk4(rhs_lambda,y0,t_grid) integrates dy/dt=rhs(t,y) "
    "over 2..256 grid points for state size 1..64. sum(a,axis) supports an explicit integer axis. "
    "minimize(objective_lambda,initial,bounds,iterations[,gradient_lambda]) minimizes your scalar "
    "objective; least_squares(residual_lambda,initial,bounds,iterations) fits your real residual vector. "
    "Bounds are [lower,upper] pairs; at most 1024 unknowns and 256 iterations. Arithmetic visit and "
    "array limits apply also inside supplied lambdas. These functions know only your inputs and "
    "expressions and do not select scientific models or access apparatus. Optimization is local "
    "and does not certify uniqueness or convergence. No Python execution, imports, attributes or files."
)


class ArrayProgram(Program):
    @staticmethod
    def _name(name):
        Program._name(name)
        if name in ARRAY_FUNCTIONS:
            raise ModelError("Arithmetic function names are reserved.")

    @staticmethod
    def _known_names(node, names):
        if isinstance(node, ast.Name) and node.id not in names and node.id not in ARRAY_FUNCTIONS and node.id not in ("pi", "e"):
            raise ModelError("Use only declared inputs, constants, functions and earlier steps.")
        if isinstance(node, ast.Lambda):
            args = [a.arg for a in node.args.args]
            if len(set(args)) != len(args) or any(a.startswith("_") for a in args):
                raise ModelError("Invalid lambda arguments.")
            ArrayProgram._known_names(node.body, names | set(args))
        else:
            for child in ast.iter_child_nodes(node):
                ArrayProgram._known_names(child, names)

    def run(self, variables):
        if set(variables) != self.variables:
            raise ModelError("The model inputs do not match the declared contract.")
        self.visits = 0
        env = {**ARRAY_FUNCTIONS, "pi": math.pi, "e": math.e, **self.constants,
               **{k: finite(np.asarray(v) if isinstance(v, list) else v) for k, v in variables.items()}}
        for name, expression in self.steps:
            env[name] = finite(self._node(expression, env))
        result = {name: finite(self._node(node, env)) for name, node in self.outputs.items()}
        if sum(np.asarray(value).size for value in result.values()) > MAX_ARRAY:
            raise ModelError("Combined output exceeds the arithmetic array limit.")
        return result
