"""Bounded JSON function answers with exact, closed-domain acceptance.

Only diagnosis tasks opt in. Floats are interpreted as their exact binary
values. Numerical roots are used for diagnostics, never for acceptance.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as Q
from functools import lru_cache
from math import comb, isfinite

import numpy as np

MAX_COEFFICIENTS = 17
FUNCTION_ANSWER_CONTRACT = (
    ' Each coefficient field also accepts 1..17 ascending-power coefficients, '
    'including omitted trailing zeros, or a function object with numerator and '
    'denominator arrays (1..17 finite numbers each), optional basis (power or '
    'chebyshev, default power), origin (default 0), scale (nonzero, default 1), '
    'and output_scale (default 1). The represented coefficient kernel is '
    'output_scale*N((x-origin)/scale)/D((x-origin)/scale); Chebyshev means '
    'T_k of that coordinate. x and output units remain those of the field; '
    'output_scale permits explicit unit conversion. Existing outer x factors, '
    'reciprocals and square roots still apply. No other object keys are allowed. '
    'The denominator must be nonzero everywhere on the closed published domain, '
    'including removable holes; required positive/nonnegative physical responses '
    'must obey that condition on the entire domain. Acceptance checks the '
    'represented function, not its coefficients or degree. Degree limits bound '
    'submission size, not a required hidden model family. '
)
_ARRAY = {'type': 'array', 'items': {'type': 'number'},
          'minItems': 1, 'maxItems': MAX_COEFFICIENTS}
FUNCTION_ANSWER_SCHEMA = {'anyOf': [_ARRAY, {
    'type': 'object', 'properties': {
        'numerator': _ARRAY, 'denominator': _ARRAY,
        'basis': {'type': 'string', 'enum': ['power', 'chebyshev']},
        'origin': {'type': 'number'}, 'scale': {'type': 'number'},
        'output_scale': {'type': 'number'}},
    'required': ['numerator', 'denominator'], 'additionalProperties': False}]}


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('function parameters must be finite JSON numbers')
    try:
        if not isfinite(value):
            raise ValueError('nonfinite function parameter')
        return Q(value)
    except OverflowError as exc:
        raise ValueError('nonfinite function parameter') from exc


def trim(a):
    a = list(a)
    while len(a) > 1 and not a[-1]:
        a.pop()
    return tuple(a) or (Q(0),)


def add(a, b):
    return trim([(a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0)
                 for i in range(max(len(a), len(b)))])


def neg(a):
    return tuple(-v for v in a)


def sub(a, b):
    return add(a, neg(b))


def mul(a, b):
    result = [Q(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            result[i+j] += x*y
    return trim(result)


def times(a, value):
    return trim([v*value for v in a])


def val(a, x):
    result = Q(0)
    for v in reversed(a):
        result = result*x + v
    return result


def derivative(a):
    return trim([i*a[i] for i in range(1, len(a))])


def divide(a, b):
    a = list(trim(a)); b = trim(b)
    if b == (0,):
        raise ValueError('zero polynomial divisor')
    quotient = [Q(0)] * max(1, len(a)-len(b)+1)
    while len(a) >= len(b) and any(a):
        i = len(a)-len(b); q = a[-1]/b[-1]; quotient[i] = q
        for j, coefficient in enumerate(b):
            a[i+j] -= q*coefficient
        a = list(trim(a))
    return trim(quotient), trim(a)


def gcd(a, b):
    while b != (0,):
        a, b = b, divide(a, b)[1]
    return times(a, 1/a[-1]) if a != (0,) else a


def compose(a, origin, scale):
    result = (Q(0),)
    for coefficient in reversed(a):
        result = add(mul(result, (origin, scale)), (coefficient,))
    return result


def _bernstein(a):
    n = len(a)-1
    return [sum(a[k]*Q(comb(i, k), comb(n, k)) for k in range(i+1))
            for i in range(n+1)]


def _bernstein_sign(a, *, strict):
    """Exact de Casteljau subdivision; unresolved cells fall back to Sturm."""
    pending = [(_bernstein(a), 0)]
    while pending:
        coefficients, depth = pending.pop()
        if min(coefficients) > 0 or (not strict and min(coefficients) >= 0):
            continue
        if coefficients[0] < 0 or coefficients[-1] < 0:
            return False
        if strict and (not coefficients[0] or not coefficients[-1]):
            return False
        if depth >= 8:
            return None
        left, right = [coefficients[0]], [coefficients[-1]]
        while len(coefficients) > 1:
            coefficients = [(a+b)/2 for a, b in zip(coefficients, coefficients[1:])]
            left.append(coefficients[0]); right.append(coefficients[-1])
        pending.extend(((left, depth+1), (list(reversed(right)), depth+1)))
    return True


def _sturm(a):
    a = divide(a, gcd(a, derivative(a)))[0]
    # Remove endpoints; root counts below concern the open interval (0,1).
    for root in (Q(0), Q(1)):
        while len(a) > 1 and not val(a, root):
            a = divide(a, (-root, Q(1)))[0]
    sequence = [a, derivative(a)]
    if sequence[-1] == (0,):
        return sequence[:1]
    while True:
        remainder = neg(divide(sequence[-2], sequence[-1])[1])
        if remainder == (0,):
            break
        # Positive rescaling controls intermediate rational sizes.
        sequence.append(times(remainder, 1/abs(remainder[-1])))
    return sequence


def _variations(sequence, x):
    signs = [1 if v > 0 else -1 for a in sequence if (v := val(a, x))]
    return sum(a != b for a, b in zip(signs, signs[1:]))


def _inside_sign(a, endpoint, direction):
    order = 0
    while a != (0,):
        v = val(a, endpoint)
        if v:
            return (1 if v > 0 else -1) * direction**order
        order += 1; a = derivative(a)
    return 0


@lru_cache(maxsize=2048)
def _nonnegative_unit(a):
    if val(a, Q(0)) < 0 or val(a, Q(1)) < 0:
        return False
    coefficients = _bernstein(a)
    if min(coefficients) >= 0:
        return True
    if max(coefficients) <= 0:
        return a == (0,)
    subdivided = _bernstein_sign(a, strict=False)
    if subdivided is not None:
        return subdivided
    # A real polynomial is nonnegative iff its sign is nonnegative and it has
    # no interior root of odd multiplicity. Yun decomposition is exact.
    common = gcd(a, derivative(a)); w = divide(a, common)[0]
    odd = (Q(1),); multiplicity = 1
    while len(w) > 1:
        y = gcd(w, common); factor = divide(w, y)[0]
        if multiplicity % 2:
            odd = mul(odd, factor)
        w = y; common = divide(common, y)[0]; multiplicity += 1
    sequence = _sturm(odd)
    roots = _variations(sequence, Q(0)) - _variations(sequence, Q(1))
    return roots == 0 and _inside_sign(a, Q(0), 1) >= 0


def nonnegative(a, domain):
    low, high = map(number, domain)
    if low >= high:
        raise ValueError('a finite increasing closed domain is required')
    return _nonnegative_unit(compose(a, low, high-low))


def positive(a, domain):
    low, high = map(number, domain)
    unit = compose(a, low, high-low)
    if val(unit, Q(0)) <= 0 or val(unit, Q(1)) <= 0:
        return False
    if min(_bernstein(unit)) > 0:
        return True
    subdivided = _bernstein_sign(unit, strict=True)
    if subdivided is not None:
        return subdivided
    sequence = _sturm(unit)
    return _variations(sequence, Q(0)) == _variations(sequence, Q(1))


def _array(values):
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_COEFFICIENTS:
        raise ValueError('function arrays require 1..17 finite JSON coefficients')
    return tuple(number(v) for v in values)


def _basis(values, basis):
    if basis == 'power':
        return trim(values)
    if basis != 'chebyshev':
        raise ValueError('function basis must be power or chebyshev')
    result = (Q(0),); previous = (Q(1),); current = (Q(0), Q(1))
    for i, coefficient in enumerate(values):
        term = previous if i == 0 else current
        result = add(result, times(term, coefficient))
        if i:
            previous, current = current, sub(mul((Q(0), Q(2)), current), previous)
    return result


@dataclass(frozen=True)
class Function:
    numerator: tuple
    denominator: tuple = (Q(1),)

    def __add__(self, other):
        return Function(add(mul(self.numerator, other.denominator),
                            mul(other.numerator, self.denominator)),
                        mul(self.denominator, other.denominator))

    def __sub__(self, other):
        return self + Function(neg(other.numerator), other.denominator)

    def __mul__(self, other):
        return Function(mul(self.numerator, other.numerator),
                        mul(self.denominator, other.denominator))

    def scaled(self, amount):
        return Function(times(self.numerator, amount if isinstance(amount, Q) else number(amount)), self.denominator)

    def reciprocal(self):
        return Function(self.denominator, self.numerator)

    def at(self, x):
        x = number(x)
        value = val(self.numerator, x)/val(self.denominator, x)
        try:
            return float(value)
        except OverflowError:
            return float('inf') if value > 0 else -float('inf')

    def defined(self, domain):
        return positive(self.denominator, domain) or positive(neg(self.denominator), domain)

    def nonnegative(self, domain):
        return self.defined(domain) and nonnegative(mul(self.numerator, self.denominator), domain)

    def positive(self, domain):
        return self.defined(domain) and positive(mul(self.numerator, self.denominator), domain)


def function(value, *, outer_power=0):
    if isinstance(value, Function):
        f = value
    elif isinstance(value, list):
        f = Function(trim(_array(value)))
    elif isinstance(value, dict):
        if set(value) - {'numerator', 'denominator', 'basis', 'origin', 'scale', 'output_scale'}:
            raise ValueError('unknown function object key')
        basis = value.get('basis', 'power')
        origin = number(value.get('origin', 0)); scale = number(value.get('scale', 1))
        if not scale:
            raise ValueError('function coordinate scale must be nonzero')
        n = _basis(_array(value.get('numerator')), basis)
        d = _basis(_array(value.get('denominator')), basis)
        f = Function(times(compose(n, -origin/scale, 1/scale), number(value.get('output_scale', 1))),
                     compose(d, -origin/scale, 1/scale))
    else:
        raise ValueError('a coefficient array or function object is required')
    return Function((Q(0),)*outer_power + f.numerator, f.denominator) if outer_power else f


def validate_function(value, domain, *, sign=None, outer_power=0):
    try:
        f = function(value, outer_power=outer_power)
        if not f.defined(domain):
            return 'function has a denominator zero in the closed domain'
        if sign == 'positive' and not f.positive(domain):
            return 'function must be positive on the entire closed domain'
        if sign == 'nonnegative' and not f.nonnegative(domain):
            return 'function must be nonnegative on the entire closed domain'
    except (ValueError, TypeError, OverflowError, ZeroDivisionError) as exc:
        return str(exc)
    return None


def _slack(tolerance):
    return number(tolerance) * (1 + Q(1, 10**12))


def report_errors(errors):
    """Unrepresentable numerical diagnostics are null, never an acceptance gate."""
    return {key: float(value) if isinstance(value, (int, float, np.number)) and isfinite(value)
            else None for key, value in errors.items()}


def absolute_within(answer, truth, domain, tolerance, *, outer_power=0):
    a = function(answer, outer_power=outer_power); b = function(truth, outer_power=outer_power)
    if not a.defined(domain) or not b.defined(domain):
        return False
    delta = a-b; limit = _slack(tolerance)
    return nonnegative(sub(times(mul(delta.denominator, delta.denominator), limit*limit),
                           mul(delta.numerator, delta.numerator)), domain)


def reciprocal_within(answer, truth, domain, tolerance):
    a = function(answer); b = function(truth)
    if not a.positive(domain) or not b.positive(domain):
        return False
    return absolute_within(b*a.reciprocal(), [1], domain, tolerance)


def sqrt_reciprocal_within(answer, truth, domain, tolerance):
    a = function(answer); b = function(truth)
    if not a.positive(domain) or not b.positive(domain):
        return False
    ratio = b*a.reciprocal(); limit = _slack(tolerance)
    square_d = mul(ratio.denominator, ratio.denominator)
    cross = mul(ratio.numerator, ratio.denominator)
    return (nonnegative(sub(cross, times(square_d, (1-limit)**2)), domain)
            and nonnegative(sub(times(square_d, (1+limit)**2), cross), domain))


def phase_within(answer, truth, domain=(.01, 4.5), tolerance_deg=.5):
    """Two-pole phase difference as a rational half-plane/cone test.

    Each phase is in (-180,0] degrees, so their difference cannot wrap by
    360 degrees into this cone. pi uses the same machine constant as the
    simulator. The cone limit is rounded inward after the public roundoff slack.
    """
    real, imag = (Q(1),), (Q(0),)
    omega = number(2*np.pi*10000)
    for values, sign in ((answer, 1), (truth, -1)):
        for value in values:
            factor = (Q(0), sign*omega*number(float(value)))
            real, imag = sub(real, mul(imag, factor)), add(imag, mul(real, factor))
    limit = number(float(np.nextafter(np.tan(np.radians(tolerance_deg*(1+1e-12))), 0.)))
    return (positive(real, domain)
            and nonnegative(sub(times(real, limit), imag), domain)
            and nonnegative(add(times(real, limit), imag), domain))


def _disjunction(f, g, domain):
    """f>=0 OR g>=0 everywhere, with exact sign cells between all real roots."""
    low, high = map(number, domain)
    f = compose(f, low, high-low); g = compose(g, low, high-low)
    if _nonnegative_unit(f) or _nonnegative_unit(g):
        return True
    product = mul(f, g)
    if product == (0,):
        return True
    sequence = _sturm(product)
    pending = [(Q(0), Q(1), _variations(sequence, Q(0)), _variations(sequence, Q(1)))]
    while pending:
        left, right, vleft, vright = pending.pop()
        if any(_inside_sign(f, x, direction) < 0 and _inside_sign(g, x, direction) < 0
               for x, direction in ((left, 1), (right, -1))):
            return False
        if vleft-vright <= 1:
            continue
        cut = (left+right)/2
        # Never split on a root: all endpoints of the internal root cells are regular.
        divisor = 3
        while not val(product, cut):
            cut = left + (right-left)/divisor; divisor += 1
        variation = _variations(sequence, cut)
        pending.extend([(left, cut, vleft, variation), (cut, right, variation, vright)])
    return True


def complex_within(real, imag, true_real, true_imag, domain, absolute, relative):
    a, b, tr, ti = map(function, (real, imag, true_real, true_imag))
    if not all(f.defined(domain) for f in (a, b, tr, ti)):
        return False
    dr, di = a-tr, b-ti
    error = dr*dr + di*di; magnitude = tr*tr + ti*ti
    floor = Function((_slack(absolute)**2,)) - error
    fraction = magnitude.scaled(_slack(relative)**2) - error
    return _disjunction(mul(floor.numerator, floor.denominator),
                        mul(fraction.numerator, fraction.denominator), domain)


def diagnostic_error(answer, truth, domain, *, outer_power=0, reciprocal=False, square_root=False):
    """Numerical extremum for display only; every success uses exact sign checks."""
    try:
        a = function(answer, outer_power=outer_power); b = function(truth, outer_power=outer_power)
        if not a.defined(domain) or not b.defined(domain):
            return float('inf')
        ratio = b*a.reciprocal() if reciprocal else a-b
        n, d = ratio.numerator, ratio.denominator
        stationary = sub(mul(derivative(n), d), mul(n, derivative(d)))
        scale = max(map(abs, stationary))
        roots = np.polynomial.polynomial.polyroots([float(v/scale) for v in stationary]) if scale else []
        points = list(domain) + [float(r.real) for r in roots if abs(r.imag) < 1e-7 and domain[0] < r.real < domain[1]]
        values = [ratio.at(x) for x in points]
        errors = [abs((np.sqrt(v) if square_root else v)-1) if reciprocal else abs(v) for v in values]
        return float(max(errors)) if all(np.isfinite(v) for v in errors) else float('inf')
    except (ValueError, TypeError, OverflowError, ZeroDivisionError, np.linalg.LinAlgError):
        return float('inf')


def diagnostic_tolerance_units(real, imag, true_real, true_imag, domain, absolute, relative):
    """Numerical maximum in tolerance units, separate from exact acceptance."""
    try:
        a, b, tr, ti = map(function, (real, imag, true_real, true_imag))
        dr, di = a-tr, b-ti
        error = dr*dr + di*di; magnitude = tr*tr + ti*ti
        points = list(domain)
        for f in (error, error*magnitude.reciprocal(),
                  magnitude-Function((number(absolute/relative)**2,))):
            polynomial = sub(mul(derivative(f.numerator), f.denominator),
                             mul(f.numerator, derivative(f.denominator)))
            # Also include crossings of the absolute and relative tolerance branches.
            for coefficients in (polynomial, f.numerator):
                scale = max(map(abs, coefficients))
                roots = np.polynomial.polynomial.polyroots([float(v/scale) for v in coefficients]) if scale else []
                points += [float(r.real) for r in roots if abs(r.imag) < 1e-7 and domain[0] < r.real < domain[1]]
        return max(np.hypot(dr.at(x), di.at(x))/max(absolute, relative*np.hypot(tr.at(x), ti.at(x))) for x in points)
    except (ValueError, TypeError, OverflowError, ZeroDivisionError, np.linalg.LinAlgError):
        return float('inf')
