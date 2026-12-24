"""Side-effect-free admission checks shared by all evaluation entrypoints."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


_SOURCE_FORMAL_TASKS_PATH = Path(__file__).resolve().parents[3] / "tools" / "evaluation" / "formal_50_tasks.json"
FORMAL_TASKS_PATH = (_SOURCE_FORMAL_TASKS_PATH if _SOURCE_FORMAL_TASKS_PATH.is_file()
                     else Path.cwd() / "tools" / "evaluation" / "formal_50_tasks.json")


@lru_cache(maxsize=1)
def formal_task_ids() -> tuple[str, ...]:
    data = json.loads(FORMAL_TASKS_PATH.read_text(encoding="utf-8"))
    task_ids = data.get("tasks") if isinstance(data, dict) else None
    if (not isinstance(task_ids, list) or len(task_ids) != 50
            or any(not isinstance(task_id, str) for task_id in task_ids)
            or len(task_ids) != len(set(task_ids))):
        raise ValueError(f"{FORMAL_TASKS_PATH} must contain exactly 50 unique task IDs")
    from phybench.tasks import BUILTIN_TASKS
    unknown = set(task_ids) - set(BUILTIN_TASKS.ids())
    if unknown:
        raise ValueError(f"Formal task selection contains unregistered IDs: {sorted(unknown)}")
    return tuple(task_ids)


_UNSPECIFIED = object()
FORMAL_OUTPUT_TOKEN_TIERS = frozenset({8192, 16384, 32768})


def validate_output_budget(max_output_tokens, *, development=False, visual_reader=_UNSPECIFIED,
                           historical=False):
    if development or historical:
        return
    if type(max_output_tokens) is not int or max_output_tokens not in FORMAL_OUTPUT_TOKEN_TIERS:
        raise ValueError("formal max_output_tokens must be one of 8192, 16384, 32768")
    if visual_reader is not _UNSPECIFIED and (type(visual_reader) is not int or visual_reader not in FORMAL_OUTPUT_TOKEN_TIERS):
        raise ValueError("formal visual reader max_output_tokens must be one of 8192, 16384, 32768")


def validate_run_scope(seed, *, development, task_ids=None, anchor_probe=False, historical=False):
    if type(development) is not bool:
        raise ValueError("development must be a boolean")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if development and seed >= 1000:
        raise ValueError("development runs require seed < 1000")
    if not development and seed < 1000:
        raise ValueError("formal runs require seed >= 1000")
    if development and anchor_probe:
        raise ValueError("development runs cannot be used as formal anchor probes")
    if task_ids is not None and not historical:
        if development:
            from phybench.tasks import BUILTIN_TASKS
            outside = set(task_ids) - set(BUILTIN_TASKS.ids())
            if outside:
                raise ValueError(f"unknown registered tasks: {sorted(outside)}")
        else:
            outside = set(task_ids) - set(formal_task_ids())
            if outside:
                raise ValueError(f"tasks outside the current formal 50: {sorted(outside)}")
