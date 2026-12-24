"""Numerical error diagnostics; diagnosis acceptance uses function_answers.

These extrema are useful for reports but are not a certificate of positivity
or whole-domain correctness for adversarial floating-point polynomials.
"""
import numpy as np


def extrema(coefficients,domain):
    """Endpoints and all real stationary points of a finite polynomial."""
    p=np.polynomial.polynomial
    a=np.asarray(coefficients,dtype=float)
    if not len(a) or not np.all(np.isfinite(a)):raise ValueError('nonfinite polynomial')
    scale=max(abs(a))
    roots=p.polyroots(p.polyder(a/scale)) if scale else []
    return list(domain)+[float(r.real) for r in roots if abs(r.imag)<1e-8 and domain[0]<r.real<domain[1]]


def polynomial_error(answer,truth,domain):
    from .function_answers import diagnostic_error
    return diagnostic_error(answer, truth, domain)


def reciprocal_relative_error(answer,truth,domain):
    """Relative error of reciprocal polynomial functions on a closed domain."""
    from .function_answers import diagnostic_error, function
    try:
        if not function(answer).positive(domain):
            return float('inf')
        return diagnostic_error(answer, truth, domain, reciprocal=True)
    except (ValueError, TypeError, OverflowError, ZeroDivisionError):
        return float('inf')
