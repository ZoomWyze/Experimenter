"""Small task-agnostic numerical tools for developer-side scientific audits.

The functions deliberately report diagnostics without imposing a universal
acceptance threshold. Task adapters define the physical observables, scales,
noise model, parameter constraints and held-out operating conditions.
"""
from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np
from scipy.optimize import least_squares


def finite_difference_jacobian(function: Callable[[np.ndarray], Sequence[float]], parameters,
                               *, relative_step: float = 1e-5) -> np.ndarray:
    """Central-difference Jacobian with steps scaled to each parameter."""
    point = np.asarray(parameters, dtype=float)
    if point.ndim != 1 or not np.all(np.isfinite(point)) or relative_step <= 0:
        raise ValueError("parameters and relative_step must be finite")
    base = np.asarray(function(point), dtype=float).reshape(-1)
    if not np.all(np.isfinite(base)):
        raise ValueError("function returned non-finite values")
    jacobian = np.empty((base.size, point.size), dtype=float)
    for index, value in enumerate(point):
        step = relative_step * max(abs(value), 1.0)
        plus, minus = point.copy(), point.copy()
        plus[index] += step
        minus[index] -= step
        high = np.asarray(function(plus), dtype=float).reshape(-1)
        low = np.asarray(function(minus), dtype=float).reshape(-1)
        if high.shape != base.shape or low.shape != base.shape:
            raise ValueError("function output shape changed during differentiation")
        jacobian[:, index] = (high - low) / (2 * step)
    return jacobian


def local_identifiability(jacobian, *, parameter_scales=None, relative_tolerance=None) -> dict:
    """Describe local Jacobian rank, with explicit scale and globality caveats."""
    matrix = np.asarray(jacobian, dtype=float)
    if matrix.ndim != 2 or not np.all(np.isfinite(matrix)):
        raise ValueError("jacobian must be a finite matrix")
    scales = np.ones(matrix.shape[1]) if parameter_scales is None else np.asarray(parameter_scales, dtype=float)
    if scales.shape != (matrix.shape[1],) or not np.all(np.isfinite(scales)) or np.any(scales <= 0):
        raise ValueError("parameter_scales must be positive and match the Jacobian columns")
    scaled = matrix * scales[np.newaxis, :]
    singular_values = np.linalg.svd(scaled, compute_uv=False)
    tolerance = (relative_tolerance if relative_tolerance is not None
                 else np.finfo(float).eps * max(scaled.shape, default=1) * (singular_values[0] if singular_values.size else 0.0))
    rank = int(np.count_nonzero(singular_values > tolerance))
    return {
        "method": "scaled local finite-difference Jacobian SVD",
        "rank": rank,
        "parameter_count": int(matrix.shape[1]),
        "singular_values": singular_values.tolist(),
        "rank_tolerance": float(tolerance),
        "locally_full_column_rank": rank == matrix.shape[1],
        "limitation": "Local rank is not a proof of global structural or practical identifiability.",
    }


def parameter_recovery(predict: Callable, observed, initial, bounds, *, sigma=1.0,
                       parameter_scales=None) -> dict:
    """Fit one shared parameter vector to all supplied observations."""
    target = np.asarray(observed, dtype=float).reshape(-1)
    uncertainty = np.broadcast_to(np.asarray(sigma, dtype=float), target.shape)
    if not np.all(np.isfinite(target)) or not np.all(np.isfinite(uncertainty)) or np.any(uncertainty <= 0):
        raise ValueError("observations and their standard uncertainties must be finite")

    def residual(parameters):
        prediction = np.asarray(predict(parameters), dtype=float).reshape(-1)
        if prediction.shape != target.shape or not np.all(np.isfinite(prediction)):
            raise ValueError("prediction shape or values do not match observations")
        return (prediction - target) / uncertainty

    fit = least_squares(residual, np.asarray(initial, dtype=float), bounds=bounds,
                        x_scale=parameter_scales or "jac", max_nfev=5000)
    jacobian = finite_difference_jacobian(residual, fit.x)
    identifiable = local_identifiability(jacobian, parameter_scales=parameter_scales)
    covariance = None
    if identifiable["locally_full_column_rank"]:
        covariance = np.linalg.pinv(jacobian.T @ jacobian, hermitian=True)
    return {
        "parameters": fit.x.tolist(),
        "standardized_residual_rms": float(np.sqrt(np.mean(fit.fun ** 2))) if fit.fun.size else 0.0,
        "standardized_residual_max_abs": float(np.max(np.abs(fit.fun))) if fit.fun.size else 0.0,
        "success": bool(fit.success),
        "termination": str(fit.message),
        "jacobian": jacobian.tolist(),
        "identifiability": identifiable,
        "linearized_parameter_covariance": covariance.tolist() if covariance is not None else None,
        "uncertainty_model": "Known per-observation standard uncertainties; shared parameters fitted jointly.",
    }


def propagate_uncertainty(jacobian, input_covariance) -> dict:
    """First-order GUM-style covariance propagation, J U J^T."""
    jac = np.asarray(jacobian, dtype=float)
    covariance = np.asarray(input_covariance, dtype=float)
    if (jac.ndim != 2 or covariance.shape != (jac.shape[1], jac.shape[1])
            or not np.all(np.isfinite(jac)) or not np.all(np.isfinite(covariance))):
        raise ValueError("Jacobian and covariance dimensions/values are invalid")
    propagated = jac @ covariance @ jac.T
    return {
        "method": "first-order covariance propagation, J U J^T",
        "covariance": propagated.tolist(),
        "standard_uncertainties": np.sqrt(np.maximum(np.diag(propagated), 0.0)).tolist(),
        "limitation": "Linearized propagation is local and does not cover nonlinearity or model discrepancy.",
    }


def baseline_compare(observed, baseline_prediction, corrected_prediction, *, sigma=1.0,
                     corrected_held_out=None, observed_held_out=None) -> dict:
    """Compare fitted families in observation units and on separately held-out data."""
    target = np.asarray(observed, dtype=float).reshape(-1)
    baseline = np.asarray(baseline_prediction, dtype=float).reshape(-1)
    corrected = np.asarray(corrected_prediction, dtype=float).reshape(-1)
    uncertainty = np.broadcast_to(np.asarray(sigma, dtype=float), target.shape)
    if any(array.shape != target.shape for array in (baseline, corrected, uncertainty)):
        raise ValueError("baseline comparison arrays must have matching shapes")
    if np.any(uncertainty <= 0) or not all(np.all(np.isfinite(a)) for a in (target, baseline, corrected, uncertainty)):
        raise ValueError("baseline comparison requires finite values and positive uncertainty")
    base_residual = (baseline - target) / uncertainty
    corrected_residual = (corrected - target) / uncertainty
    result = {
        "measurement_standard_uncertainty": uncertainty.tolist(),
        "baseline_standardized_rms": float(np.sqrt(np.mean(base_residual ** 2))),
        "baseline_standardized_max_abs": float(np.max(np.abs(base_residual))),
        "corrected_standardized_rms": float(np.sqrt(np.mean(corrected_residual ** 2))),
        "corrected_standardized_max_abs": float(np.max(np.abs(corrected_residual))),
    }
    if corrected_held_out is not None or observed_held_out is not None:
        if corrected_held_out is None or observed_held_out is None:
            raise ValueError("both held-out observations and predictions are required")
        expected = np.asarray(observed_held_out, dtype=float).reshape(-1)
        predicted = np.asarray(corrected_held_out, dtype=float).reshape(-1)
        if expected.shape != predicted.shape or not np.all(np.isfinite(expected)) or not np.all(np.isfinite(predicted)):
            raise ValueError("held-out values must have matching finite shapes")
        result["corrected_held_out_max_abs_error"] = float(np.max(np.abs(predicted - expected))) if expected.size else 0.0
    return result
