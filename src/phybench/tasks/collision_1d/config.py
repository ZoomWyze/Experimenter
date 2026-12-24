"""Versioned public configuration for the collision task."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any


_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "configs" / "result_only_v3.json"


def _number(value: Any, name: str) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"collision config {name} must be finite")
    return float(value)


def _range(value: Any, name: str, *, strictly_positive: bool = False) -> tuple[float, float]:
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"collision config {name} must be a two-item list")
    lower, upper = (_number(item, name) for item in value)
    if (strictly_positive and lower <= 0.0) or lower >= upper:
        raise ValueError(f"collision config {name} has invalid bounds")
    return lower, upper


def validate_config(config: dict[str, Any]) -> None:
    if config.get("task_id") != "collision_1d":
        raise ValueError("collision config task_id must be 'collision_1d'")
    if type(config.get("version")) is not int or config["version"] < 1:
        raise ValueError("collision config version must be positive")
    if config.get("status") not in {"provisional", "frozen"}:
        raise ValueError("collision config status is invalid")
    masses = config.get("allowed_masses_kg")
    if not isinstance(masses, list) or len(masses) < 2 or any(_number(item, "mass") <= 0 for item in masses):
        raise ValueError("collision config allowed masses are invalid")
    _range(config.get("velocity_range_m_s"), "velocity range")
    relative_low, relative_high = _range(config.get("relative_speed_range_m_s"), "relative speed range", strictly_positive=True)
    if relative_low >= relative_high:
        raise ValueError("collision relative speed range is invalid")
    if type(config.get("max_tool_calls")) is not int or config["max_tool_calls"] <= 0:
        raise ValueError("collision max_tool_calls must be positive")
    levels = config.get("levels")
    if not isinstance(levels, dict) or set(levels) != {"L1", "L2", "L3", "L4"}:
        raise ValueError("collision levels must contain L1, L2, L3, and L4")
    measurement = config.get("measurement")
    if not isinstance(measurement, dict):
        raise ValueError("collision measurement config is missing")
    if _number(measurement.get("gate_spacing_m"), "gate spacing") <= 0:
        raise ValueError("collision gate spacing must be positive")
    if _number(measurement.get("timestamp_noise_std_s"), "timestamp noise") < 0:
        raise ValueError("collision timestamp noise must be nonnegative")
    if _number(measurement.get("restitution_jitter_std"), "restitution jitter") < 0:
        raise ValueError("collision restitution jitter must be nonnegative")
    statistics = config.get("statistics")
    if not isinstance(statistics, dict):
        raise ValueError("collision statistics config is missing")
    if type(statistics.get("minimum_monte_carlo_replicates")) is not int or statistics["minimum_monte_carlo_replicates"] < 10000:
        raise ValueError("collision power contract requires at least 10000 replicates")
    scenario = config.get("scenario_generation")
    if not isinstance(scenario, dict) or scenario.get("version") not in {"collision-1d-seeded-v1", "collision-1d-seeded-v2", "collision-1d-seeded-v3"}:
        raise ValueError("collision scenario generator version is unsupported")
    _range(scenario.get("restitution_mean_range"), "restitution mean range")
    allowed_low, allowed_high = _range(scenario.get("restitution_allowed_range"), "restitution allowed range")
    if not 0.0 <= allowed_low < allowed_high <= 1.0:
        raise ValueError("collision restitution bounds must be within [0, 1]")
    impulse_low, impulse_high = _range(scenario.get("external_impulse_magnitude_range_n_s"), "impulse range", strictly_positive=True)
    if impulse_low < _number(statistics.get("minimum_detectable_external_impulse_n_s"), "minimum impulse"):
        raise ValueError("collision impulse range starts below the detectable impulse")


def load_collision_config(path: str | Path | None = None) -> tuple[dict[str, Any], str]:
    configured = path or os.environ.get("PHYBENCH_COLLISION_CONFIG")
    source = Path(configured).expanduser().resolve() if configured else _DEFAULT_CONFIG_PATH
    try:
        config = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"unable to load collision config {source}: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError("collision config root must be an object")
    validate_config(config)
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return copy.deepcopy(config), hashlib.sha256(canonical.encode("utf-8")).hexdigest()
