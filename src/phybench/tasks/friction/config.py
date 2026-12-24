"""Versioned public configuration for the friction task."""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any


_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "configs" / "result_only_v3.json"


def _finite_number(value: Any, name: str) -> float:
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"friction config {name} must be a finite number")
    return float(value)


def _validate_config(config: dict[str, Any]) -> None:
    if config.get("task_id") != "friction":
        raise ValueError("friction config task_id must be 'friction'")
    if not isinstance(config.get("version"), int) or config["version"] < 1:
        raise ValueError("friction config version must be a positive integer")
    masses = config.get("allowed_masses_g")
    if not isinstance(masses, list) or len(masses) < 2 or any(
        not isinstance(value, int) or value <= 0 for value in masses
    ):
        raise ValueError("friction config allowed_masses_g is invalid")
    angle_range = config.get("angle_range_deg")
    if not isinstance(angle_range, list) or len(angle_range) != 2:
        raise ValueError("friction config angle_range_deg is invalid")
    angle_min = _finite_number(angle_range[0], "angle_range_deg[0]")
    angle_max = _finite_number(angle_range[1], "angle_range_deg[1]")
    if not 0.0 <= angle_min < angle_max < 90.0:
        raise ValueError("friction config angle range must be within [0, 90)")
    if not isinstance(config.get("max_tool_calls"), int) or config["max_tool_calls"] <= 0:
        raise ValueError("friction config max_tool_calls must be positive")

    required_objects = (
        "relative_error_tolerances",
        "measurement_requirements",
        "model_selection",
        "visual",
        "hidden_parameter_ranges",
        "scenario_generation",
        "levels",
    )
    for name in required_objects:
        if not isinstance(config.get(name), dict):
            raise ValueError(f"friction config {name} must be an object")
    if set(config["levels"]) != {"L1", "L2", "L3", "L4"}:
        raise ValueError("friction config levels must contain exactly L1, L2, L3, and L4")
    for level, settings in config["levels"].items():
        if not isinstance(settings, dict):
            raise ValueError(f"friction config level {level} must be an object")
        _finite_number(settings.get("position_noise_std_m"), f"{level} position noise")
        _finite_number(settings.get("angle_noise_std_deg"), f"{level} angle noise")
    visual = config["visual"]
    if "optical_blur_px" in visual:
        raise ValueError("friction config visual.optical_blur_px is obsolete: Isaac instrument captures do not use per-level blur; remove this field")
    if not isinstance(visual.get("motion_frame_counts"), list) or not visual["motion_frame_counts"]:
        raise ValueError("friction config visual motion_frame_counts is invalid")
    if visual.get("default_motion_frame_count") not in visual["motion_frame_counts"]:
        raise ValueError("friction config default visual frame count is not allowed")
    if set(visual["motion_frame_counts"]) != {6, 8, 10}:
        raise ValueError("friction config visual frame counts must be 6, 8, and 10")
    window_range = visual.get("motion_window_range_s")
    if not isinstance(window_range, list) or len(window_range) != 2:
        raise ValueError("friction config visual motion window range is invalid")
    window_min = _finite_number(window_range[0], "visual motion window minimum")
    window_max = _finite_number(window_range[1], "visual motion window maximum")
    if window_min <= 0.0 or window_min > window_max:
        raise ValueError("friction config visual motion window range is invalid")
    distance_max = _finite_number(visual.get("distance_scale_max_m"), "visual distance scale")
    if distance_max <= 0.0:
        raise ValueError("friction config visual distance scale must be positive")
    maximum_unopposed_travel = (
        0.5 * 9.81 * math.sin(math.radians(angle_max)) * window_max ** 2
    )
    if maximum_unopposed_travel >= distance_max and not visual.get("stop_at_track_end", False):
        raise ValueError("friction config visual motion window can exceed the distance scale")
    for name, bounds in config["hidden_parameter_ranges"].items():
        if not isinstance(bounds, list) or len(bounds) != 2:
            raise ValueError(f"friction config hidden range {name} is invalid")
        lower = _finite_number(bounds[0], f"{name} lower bound")
        upper = _finite_number(bounds[1], f"{name} upper bound")
        if lower < 0.0 or lower > upper:
            raise ValueError(f"friction config hidden range {name} is invalid")
    scenario = config["scenario_generation"]
    if scenario.get("version") != "friction-paired-v2":
        raise ValueError("friction config scenario generator version is unsupported")
    for name in (
        "mu_s_range",
        "mu_k_ratio_range",
        "mu_0_ratio_range",
        "velocity_coefficient_s_per_m_range",
    ):
        bounds = scenario.get(name)
        if not isinstance(bounds, list) or len(bounds) != 2:
            raise ValueError(f"friction config scenario {name} is invalid")
        lower = _finite_number(bounds[0], f"scenario {name} lower bound")
        upper = _finite_number(bounds[1], f"scenario {name} upper bound")
        if lower < 0.0 or lower > upper:
            raise ValueError(f"friction config scenario {name} is invalid")
    if (
        float(scenario["mu_k_ratio_range"][1]) >= 1.0
        or float(scenario["mu_0_ratio_range"][1]) >= 1.0
    ):
        raise ValueError("friction kinetic/static scenario ratios must stay below one")


def load_friction_config(path: str | Path | None = None) -> tuple[dict[str, Any], str]:
    """Load, validate, and hash the public friction configuration."""
    configured_path = path or os.environ.get("PHYBENCH_FRICTION_CONFIG")
    source = Path(configured_path).expanduser().resolve() if configured_path else _DEFAULT_CONFIG_PATH
    try:
        config = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"unable to load friction config {source}: {exc}") from exc
    if not isinstance(config, dict):
        raise ValueError("friction config root must be an object")
    _validate_config(config)
    canonical = json.dumps(config, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return copy.deepcopy(config), digest
