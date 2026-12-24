"""Numerical measurements shared by the collision lab and evaluator."""

from __future__ import annotations

import math
from typing import Any, Iterable

import numpy as np


def event_time(event: dict[str, Any]) -> float:
    times = event.get("beam_times_s")
    if not isinstance(times, list) or len(times) != 2:
        raise ValueError("event must contain two beam timestamps")
    values = [float(value) for value in times]
    if not all(math.isfinite(value) for value in values):
        raise ValueError("event timestamps must be finite")
    return float(sum(values) / 2.0)


def signed_velocity_from_event(event: dict[str, Any], gate_spacing_m: float) -> float:
    times = event.get("beam_times_s")
    if not isinstance(times, list) or len(times) != 2:
        raise ValueError("event must contain two beam timestamps")
    delta_t = abs(float(times[1]) - float(times[0]))
    if not math.isfinite(delta_t) or delta_t <= 0.0:
        raise ValueError("event beam timestamps must have positive separation")
    order = str(event.get("beam_order", ""))
    if order == "beam_1_then_beam_2":
        sign = 1.0
    elif order == "beam_2_then_beam_1":
        sign = -1.0
    else:
        raise ValueError("event beam_order is invalid")
    return sign * float(gate_spacing_m) / delta_t


def pair_collision_events(trial: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Select latest pre-contact and earliest post-contact event for each car."""
    events = trial.get("events")
    if not isinstance(events, list):
        raise ValueError("trial events must be a list")
    paired: dict[str, dict[str, Any]] = {}
    for vehicle_id in ("A", "B"):
        vehicle_events = [row for row in events if isinstance(row, dict) and row.get("vehicle_id") == vehicle_id]
        pre = sorted((row for row in vehicle_events if row.get("phase") == "pre"), key=event_time)
        post = sorted((row for row in vehicle_events if row.get("phase") == "post"), key=event_time)
        if not pre or not post:
            raise ValueError(f"vehicle {vehicle_id} has no unique pre/post event")
        paired[vehicle_id] = {"pre": pre[-1], "post": post[0]}
    return paired


def analyze_collision_trial(
    trial: dict[str, Any],
    *,
    mass_a_kg: float,
    mass_b_kg: float,
    gate_spacing_m: float,
    a_drag_m_s2: float = 0.0,
    drag_se_m_s2: float = 0.0,
    timestamp_noise_std_s: float = 0.0005,
) -> dict[str, Any]:
    paired = pair_collision_events(trial)
    u_a = signed_velocity_from_event(paired["A"]["pre"], gate_spacing_m)
    u_b = signed_velocity_from_event(paired["B"]["pre"], gate_spacing_m)
    v_a = signed_velocity_from_event(paired["A"]["post"], gate_spacing_m)
    v_b = signed_velocity_from_event(paired["B"]["post"], gate_spacing_m)
    marker = trial.get("collision_marker")
    collision_time = float(marker["timestamp_s"]) if isinstance(marker, dict) and "timestamp_s" in marker else None
    if collision_time is not None:
        u_a -= a_drag_m_s2 * math.copysign(1.0, u_a) * max(0.0, collision_time - event_time(paired["A"]["pre"]))
        u_b -= a_drag_m_s2 * math.copysign(1.0, u_b) * max(0.0, collision_time - event_time(paired["B"]["pre"]))
        v_a += a_drag_m_s2 * math.copysign(1.0, v_a) * max(0.0, event_time(paired["A"]["post"]) - collision_time)
        v_b += a_drag_m_s2 * math.copysign(1.0, v_b) * max(0.0, event_time(paired["B"]["post"]) - collision_time)
    chosen = [paired[c][phase] for c,phase in (("A","pre"),("B","pre"),("A","post"),("B","post"))]
    gate_velocities = [signed_velocity_from_event(e, gate_spacing_m) for e in chosen]
    sensitivity = [math.copysign(1.,v)*(event_time(e)-collision_time) if collision_time is not None else 0.
                   for e,v in zip(chosen,gate_velocities)]
    velocity_variances = [2*timestamp_noise_std_s**2*(v**4/gate_spacing_m**2 + a_drag_m_s2**2/4)
                          for v in gate_velocities]
    delta_u = u_a - u_b
    delta_v = v_b - v_a
    if delta_u <= 0.0:
        raise ValueError("paired events do not describe an approaching collision")
    before = mass_a_kg * u_a + mass_b_kg * u_b
    after = mass_a_kg * v_a + mass_b_kg * v_b
    return {
        "velocity_variances": velocity_variances,
        "drag_sensitivity": sensitivity,
        "drag_se_m_s2": float(drag_se_m_s2),
        "mass_ids": [int(trial["mass_a_g"]), int(trial["mass_b_g"])],
        "trial_id": int(trial["trial_id"]),
        "condition_key": (
            int(trial["mass_a_g"]),
            int(trial["mass_b_g"]),
            round(float(trial["configured_velocity_a_m_s"]), 6),
            round(float(trial["configured_velocity_b_m_s"]), 6),
        ),
        "mass_a_kg": float(mass_a_kg),
        "mass_b_kg": float(mass_b_kg),
        "u_a_m_s": u_a,
        "u_b_m_s": u_b,
        "v_a_m_s": v_a,
        "v_b_m_s": v_b,
        "delta_u_m_s": delta_u,
        "delta_v_m_s": delta_v,
        "p_before_kg_m_s": before,
        "p_after_kg_m_s": after,
        "delta_p_kg_m_s": after - before,
        "kinetic_before_j": 0.5 * (mass_a_kg * u_a * u_a + mass_b_kg * u_b * u_b),
        "kinetic_after_j": 0.5 * (mass_a_kg * v_a * v_a + mass_b_kg * v_b * v_b),
        "event_ids": [
            paired["A"]["pre"]["event_id"], paired["B"]["pre"]["event_id"],
            paired["A"]["post"]["event_id"], paired["B"]["post"]["event_id"],
        ],
    }


def fit_drag(calibrations: Iterable[dict[str, Any]]) -> dict[str, Any]:
    values: list[float] = []
    slopes: list[float] = []
    variances = []
    directions: set[str] = set()
    for calibration in calibrations:
        samples = calibration.get("samples")
        if not isinstance(samples, list) or len(samples) < 3:
            continue
        times = np.asarray([float(row["t_s"]) for row in samples], dtype=float)
        velocities = np.asarray([float(row["velocity_m_s"]) for row in samples], dtype=float)
        if len(np.unique(times)) < 3:
            continue
        if not np.all(np.isfinite(times)) or not np.all(np.isfinite(velocities)):
            continue
        slope, intercept = np.polyfit(times, velocities, 1)
        residual = velocities-(intercept+slope*times)
        # Quantization cannot make a flat/short coast arbitrarily precise.
        variances.append(max(float(residual@residual)/(len(times)-2), .005**2/12)
                         /float(np.sum((times-times.mean())**2)))
        initial = float(velocities[0])
        if abs(initial) < 1e-9:
            continue
        direction = "positive" if initial > 0 else "negative"
        directions.add(direction)
        values.append(float(-slope * (1.0 if initial > 0 else -1.0)))
        slopes.append(float(slope))
    if not values:
        return {"valid": False, "a_drag_m_s2": None, "directions": sorted(directions), "calibration_count": 0}
    weights = 1/np.asarray(variances)
    estimate = float(np.dot(weights,values)/weights.sum())
    standard_error = math.sqrt(1/float(weights.sum()))
    return {
        "valid": True,
        "a_drag_m_s2": estimate,
        "se_m_s2": max(standard_error, 1e-6),
        "directions": sorted(directions),
        "calibration_count": len(values),
        "slopes_m_s2": slopes,
    }


def _velocity_covariance(rows, coefficients):
    """Propagate independent gate errors and episode-shared drag error."""
    independent = np.array([np.dot(np.square(c), r.get("velocity_variances", [1e-6]*4))
                            for r,c in zip(rows,coefficients)])
    drag = np.array([np.dot(c,r.get("drag_sensitivity", [0.]*4))*r.get("drag_se_m_s2",0.)
                     for r,c in zip(rows,coefficients)])
    return np.diag(np.maximum(independent,1e-14)) + np.outer(drag,drag)


def momentum_covariance(rows, mass_noise_std_kg=math.sqrt(.0005**2+.001**2/12)):
    coefficients = [[-r["mass_a_kg"],-r["mass_b_kg"],r["mass_a_kg"],r["mass_b_kg"]] for r in rows]
    covariance = _velocity_covariance(rows,coefficients)
    # One mass calibration is reused across all appearances of a mass ID,
    # including A and B within the same trial.
    ids = sorted({m for r in rows for m in r.get("mass_ids", r["condition_key"][:2])})
    for mass_id in ids:
        gradient=[]
        for r in rows:
            a,b = r.get("mass_ids",r["condition_key"][:2])
            gradient.append((r["v_a_m_s"]-r["u_a_m_s"] if a==mass_id else 0.) +
                            (r["v_b_m_s"]-r["u_b_m_s"] if b==mass_id else 0.))
        g=np.asarray(gradient)*mass_noise_std_kg
        covariance += np.outer(g,g)
    return covariance


def fit_restitution(rows: Iterable[dict[str, Any]], jitter_std=.015) -> dict[str, Any]:
    rows=list(rows)
    invalid={"valid":False,"estimate":None,"se":None,"residuals":[]}
    if len(rows)<2: return invalid
    x=np.array([r["delta_u_m_s"] for r in rows]); y=np.array([r["delta_v_m_s"] for r in rows])
    if not np.all(np.isfinite(x+y)) or np.any(x<=0): return invalid
    estimate=float(x@y/(x@x))
    for _ in range(5):
        coefficients=[[ -estimate, estimate, -1., 1.]]*len(rows)
        covariance=_velocity_covariance(rows,coefficients)+np.diag((jitter_std*x)**2)
        precision_x=np.linalg.solve(covariance,x)
        estimate=float(precision_x@y/(precision_x@x))
    se=math.sqrt(1/float(precision_x@x))
    return {"valid":True,"estimate":estimate,"se":se,"ci95":[estimate-1.95996398454*se,estimate+1.95996398454*se],
            "residuals":(y-estimate*x).tolist(),"method":"iterated_GLS_errors_in_variables_shared_drag",
            "interval":"normal_known_instrument_and_jitter_variance"}


def fit_impulse(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    rows=list(rows)
    invalid={"valid":False,"estimate":None,"se":None,"mass_slope":None,"speed_slope":None,"residuals":[],
             "mass_speed_correlation":None,"condition_number":None,"reason":"unidentifiable_design"}
    if len(rows)<4:return invalid
    mass=np.array([sum(r["condition_key"][:2])/1000 for r in rows])
    speed=np.array([r["condition_key"][2]-r["condition_key"][3] for r in rows])
    if np.std(mass)<1e-12 or np.std(speed)<1e-12:return invalid
    z_mass=(mass-mass.mean())/mass.std();z_speed=(speed-speed.mean())/speed.std()
    design=np.column_stack([np.ones(len(rows)),z_mass,z_speed])
    if np.linalg.matrix_rank(design)<3:return invalid
    y=np.array([r["delta_p_kg_m_s"] for r in rows])
    covariance=momentum_covariance(rows)
    precision_design=np.linalg.solve(covariance,design)
    beta_cov=np.linalg.inv(design.T@precision_design)
    beta=beta_cov@precision_design.T@y
    residual=y-design@beta
    return {"valid":True,"estimate":float(beta[0]),"se":float(math.sqrt(beta_cov[0,0])),
            "mass_slope":float(beta[1]),"speed_slope":float(beta[2]),
            "slope_standard_errors":np.sqrt(np.diag(beta_cov)[1:]).tolist(),
            "residuals":residual.tolist(),"mass_speed_correlation":float(np.corrcoef(z_mass,z_speed)[0,1]),
            "condition_number":float(np.linalg.cond(design)),"method":"GLS_shared_mass_and_drag"}


def standardized_residuals(values: Iterable[float]) -> list[float]:
    values = np.asarray(list(values), dtype=float)
    if len(values) < 2:
        return [0.0 for _ in values]
    center = float(np.median(values))
    mad = float(np.median(np.abs(values - center)))
    scale = 1.4826 * mad
    if scale <= 1e-12:
        scale = max(float(np.std(values, ddof=1)), 1e-12)
    return ((values - center) / scale).tolist()


def momentum_uncertainty(
    row: dict[str, Any],
    *,
    timestamp_noise_std_s: float,
    gate_spacing_m: float,
    mass_noise_std_kg: float,
) -> float:
    """First-order uncertainty for one measured momentum change."""
    sigma_dt = math.sqrt(2.0) * float(timestamp_noise_std_s)

    def sigma_v(value: float) -> float:
        return float(value) ** 2 * sigma_dt / float(gate_spacing_m)

    mass_a = float(row["mass_a_kg"])
    mass_b = float(row["mass_b_kg"])
    u_a, u_b = float(row["u_a_m_s"]), float(row["u_b_m_s"])
    v_a, v_b = float(row["v_a_m_s"]), float(row["v_b_m_s"])
    variance = (
        mass_a ** 2 * (sigma_v(u_a) ** 2 + sigma_v(v_a) ** 2)
        + mass_b ** 2 * (sigma_v(u_b) ** 2 + sigma_v(v_b) ** 2)
        + (v_a - u_a) ** 2 * float(mass_noise_std_kg) ** 2
        + (v_b - u_b) ** 2 * float(mass_noise_std_kg) ** 2
    )
    return max(math.sqrt(variance), 1e-9)


def normalized_momentum_residuals(
    rows: Iterable[dict[str, Any]],
    *,
    center_n_s: float,
    timestamp_noise_std_s: float,
    gate_spacing_m: float,
    mass_noise_std_kg: float,
) -> list[float]:
    return [
        (float(row["delta_p_kg_m_s"]) - float(center_n_s))
        / momentum_uncertainty(
            row,
            timestamp_noise_std_s=timestamp_noise_std_s,
            gate_spacing_m=gate_spacing_m,
            mass_noise_std_kg=mass_noise_std_kg,
        )
        for row in rows
    ]
