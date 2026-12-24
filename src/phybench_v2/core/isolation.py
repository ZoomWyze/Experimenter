"""Public-surface isolation: whitelist projection and forbidden env var checks (G13)."""

from __future__ import annotations

import copy
import math
from typing import Any, Mapping

FORBIDDEN_KEY_SUBSTRINGS = (
    "tolerance",
    "error_formula",
    "normalization",
    "ground_truth",
    "oracle",
    "hidden_",
    "anomaly_flag",
    "is_anomaly",
    "difficulty_label",
)

FORBIDDEN_ENV_PREFIXES = ("PHYBENCH_HIDDEN_",)
FORBIDDEN_ENV_EXACT = ("PHYBENCH_TITRATION_DIFFICULTY", "PHYBENCH_FRICTION_DIFFICULTY")


def project_public_payload(payload: Mapping[str, Any], allowed_keys: frozenset[str]) -> dict[str, Any]:
    """Project a dict onto an explicit whitelist; reject unregistered or leaky keys."""
    if not isinstance(payload, Mapping):
        raise ValueError("public payload must be a mapping")
    if any(type(key) is not str for key in payload):
        raise ValueError("public payload object keys must be strings")
    unregistered = set(payload.keys()) - set(allowed_keys)
    if unregistered:
        raise ValueError(f"unregistered public fields rejected: {sorted(unregistered)}")
    def inspect_nested(value: Any) -> None:
        if type(value) is dict:
            for key, child in value.items():
                if not isinstance(key, str):
                    raise ValueError("public payload object keys must be strings")
                lowered = key.lower()
                if any(bad in lowered for bad in FORBIDDEN_KEY_SUBSTRINGS):
                    raise ValueError(f"forbidden private field name in public payload: {key}")
                inspect_nested(child)
        elif type(value) is list:
            for child in value:
                inspect_nested(child)

        elif type(value) is float:
            if not math.isfinite(value):
                raise ValueError("non-finite public number")
        elif value is not None and type(value) not in (str, int, bool):
            raise ValueError("public payload must contain only JSON values")

    snapshot = dict(payload)
    inspect_nested(snapshot)
    return copy.deepcopy(snapshot)


def audit_environment_vars(env: Mapping[str, str]) -> list[str]:
    """Return list of forbidden privileged/difficulty override env vars present in env."""
    violations: list[str] = []
    for key in sorted(env.keys()):
        normalized = key.upper()
        if normalized in FORBIDDEN_ENV_EXACT or any(normalized.startswith(p) for p in FORBIDDEN_ENV_PREFIXES):
            violations.append(key)
    return violations
