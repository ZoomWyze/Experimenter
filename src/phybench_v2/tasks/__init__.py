"""Native phybench_v2 task entries with configurable S=C gate enforcement."""

from __future__ import annotations

from phybench_v2.registry import BLOCKED_SC_TASKS, ENFORCE_SC_BLOCK, task_implementation_allowed


def require_allowed(task_id: str, *, enforce_sc_block: bool | None = None) -> None:
    strict = ENFORCE_SC_BLOCK if enforce_sc_block is None else bool(enforce_sc_block)
    if not task_implementation_allowed(task_id, enforce_sc_block=strict):
        if strict and task_id in BLOCKED_SC_TASKS:
            raise PermissionError(
                f"task {task_id!r} is hard-blocked pending G01 scientific mechanism review"
            )
        raise PermissionError(f"task {task_id!r} is not in the formal 50-task registry")
