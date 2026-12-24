"""Scientific estimators shared by both friction benchmark tracks."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Iterable

import numpy as np

from .config import load_friction_config


GRAVITY_M_S2 = 9.81


def _paired_samples(t_s: Iterable[float], position_m: Iterable[float]) -> tuple[np.ndarray, np.ndarray]:
    t = np.asarray(list(t_s), dtype=float)
    x = np.asarray(list(position_m), dtype=float)
    if t.ndim != 1 or x.ndim != 1 or len(t) != len(x) or len(t) < 3:
        raise ValueError("at least three paired time/position samples are required")
    if not np.all(np.isfinite(t)) or not np.all(np.isfinite(x)) or np.any(np.diff(t) <= 0):
        raise ValueError("samples must be finite and time must be strictly increasing")
    return t, x


def fit_acceleration(t_s: Iterable[float], position_m: Iterable[float]) -> float:
    """Fit x(t)=b+v0*t+0.5*a*t^2 and return acceleration in m/s2."""
    t, x = _paired_samples(t_s, position_m)
    coefficient = float(np.polyfit(t - t[0], x, 2)[0])
    return 2.0 * coefficient


def analyze_motion_trial(row: dict[str, Any]) -> dict[str, float]:
    """Derive acceleration, mean velocity, fit error, and effective friction."""
    t, x = _paired_samples(row["t_s"], row["position_m"])
    shifted = t - t[0]
    coefficients = np.polyfit(shifted, x, 2)
    fitted = np.polyval(coefficients, shifted)
    acceleration = 2.0 * float(coefficients[0])
    angle = float(row.get("commanded_angle_deg", row.get("angle_deg")))
    return {
        "trial_id": row["trial_id"],
        "mass_g": int(row["mass_g"]),
        "angle_deg": angle,
        "acceleration_m_s2": acceleration,
        "mean_velocity_m_s": float((x[-1] - x[0]) / (t[-1] - t[0])),
        "position_rmse_m": float(np.sqrt(np.mean((x - fitted) ** 2))),
        "mu_estimate": mu_from_acceleration(angle, acceleration),
    }


def mu_from_acceleration(
    angle_deg: float,
    acceleration_m_s2: float,
    gravity_m_s2: float = GRAVITY_M_S2,
) -> float:
    """Infer kinetic friction from a signed along-plane acceleration."""
    theta = math.radians(float(angle_deg))
    denominator = gravity_m_s2 * math.cos(theta)
    if denominator <= 0.0:
        raise ValueError("angle must leave a positive normal-force component")
    return (gravity_m_s2 * math.sin(theta) - float(acceleration_m_s2)) / denominator


def _condition_groups(static_trials: list[dict[str, Any]]) -> dict[tuple[int, float], list[bool]]:
    groups: dict[tuple[int, float], list[bool]] = defaultdict(list)
    for row in static_trials:
        angle = float(row.get("commanded_angle_deg", row["angle_deg"]))
        groups[(int(row["mass_g"]), round(angle, 6))].append(bool(row["moving"]))
    return groups


def analyze_static_threshold(
    static_trials: list[dict[str, Any]],
    *,
    mass_threshold_tolerance_deg: float | None = None,
) -> dict[str, Any]:
    """Robustly bracket the onset angle and diagnose repeated conflicts."""
    groups = _condition_groups(static_trials)
    conflicts = [key for key, values in groups.items() if len(set(values)) > 1]
    resolved_conflicts = [
        key
        for key, values in groups.items()
        if len(set(values)) > 1 and len(values) >= 3 and sum(values) * 2 != len(values)
    ]
    decided: list[tuple[int, float, bool]] = []
    for (mass, angle), values in groups.items():
        moving_votes = sum(values)
        if moving_votes * 2 == len(values):
            continue
        decided.append((mass, angle, moving_votes * 2 > len(values)))
    stationary = [angle for _, angle, moving in decided if not moving]
    moving = [angle for _, angle, moving in decided if moving]
    if not stationary or not moving:
        raise ValueError("both static and moving threshold observations are required")
    lower, upper = max(stationary), min(moving)
    if lower > upper:
        raise ValueError("static and moving observations do not bracket a threshold")
    theta = 0.5 * (lower + upper)

    per_mass: dict[int, float] = {}
    for mass in sorted({item[0] for item in decided}):
        mass_static = [angle for m, angle, state in decided if m == mass and not state]
        mass_moving = [angle for m, angle, state in decided if m == mass and state]
        if mass_static and mass_moving and max(mass_static) <= min(mass_moving):
            per_mass[mass] = 0.5 * (max(mass_static) + min(mass_moving))

    angle_counts: dict[float, int] = defaultdict(int)
    for (_, angle), values in groups.items():
        angle_counts[angle] += len(values)
    repeat_count = sum(
        count >= 2 and lower - 1.0 <= angle <= upper + 1.0
        for angle, count in angle_counts.items()
    )
    spread = max(per_mass.values()) - min(per_mass.values()) if len(per_mass) >= 2 else None
    if mass_threshold_tolerance_deg is None:
        config, _ = load_friction_config()
        mass_threshold_tolerance_deg = float(
            config["measurement_requirements"]["mass_threshold_tolerance_deg"]
        )
    return {
        "theta_c_deg": theta,
        "mu_s": math.tan(math.radians(theta)),
        "lower_static_deg": lower,
        "upper_moving_deg": upper,
        "bracket_width_deg": upper - lower,
        "conflicting_conditions": [
            {"mass_g": mass, "angle_deg": angle} for mass, angle in conflicts
        ],
        "resolved_conflicting_conditions": [
            {"mass_g": mass, "angle_deg": angle} for mass, angle in resolved_conflicts
        ],
        "anomaly_detected": bool(conflicts),
        "anomaly_rechecked": bool(resolved_conflicts),
        "threshold_repeat_count": int(repeat_count),
        "per_mass_theta_c_deg": {str(key): value for key, value in per_mass.items()},
        "mass_invariant": bool(
            spread is not None and spread <= float(mass_threshold_tolerance_deg)
        ),
        "mass_threshold_spread_deg": spread,
    }


def estimate_static_mu(static_trials: list[dict[str, Any]]) -> float:
    return float(analyze_static_threshold(static_trials)["mu_s"])


def analyze_dynamic_models(
    dynamic_trials: list[dict[str, Any]],
    *,
    model_selection: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Use the declared ODE; acceleration summaries retain their quadratic definition."""
    from .inverse import fit_dynamic
    result=fit_dynamic(dynamic_trials)
    result['trials']=[analyze_motion_trial(row) for row in dynamic_trials]
    return result


def estimate_kinetic_mu(
    dynamic_trials: list[dict[str, Any]],
    gravity_m_s2: float = GRAVITY_M_S2,
) -> float:
    values = [
        mu_from_acceleration(row["angle_deg"], row["acceleration_m_s2"], gravity_m_s2)
        for row in dynamic_trials
    ]
    if not values or not np.all(np.isfinite(values)):
        raise ValueError("at least one finite dynamic trial is required")
    return float(np.mean(values))
