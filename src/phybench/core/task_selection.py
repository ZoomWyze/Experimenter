"""Explicit runtime task enablement shared by Studio and Isaac."""

from __future__ import annotations

import os


def enabled_task_ids(available, setting: str | None = None) -> tuple[str, ...]:
    available = tuple(available)
    value = os.environ.get("PHYBENCH_ENABLED_TASKS", "") if setting is None else setting
    if not value.strip():
        return available
    selected = tuple(item.strip() for item in value.split(","))
    if len(set(selected)) != len(selected) or any(item not in available for item in selected):
        raise ValueError("PHYBENCH_ENABLED_TASKS must contain unique registered task ids")
    return selected
