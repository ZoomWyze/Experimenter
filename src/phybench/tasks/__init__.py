"""Built-in benchmark task plugins discovered from ``phybench.tasks.*.spec``."""

from __future__ import annotations

import importlib
import pkgutil

from phybench.core.registry import TaskRegistry
from phybench.core.task import TaskSpec


def discover_builtin_tasks() -> TaskRegistry:
    """Discover lightweight task specs without importing any Isaac Sim runner."""

    registry = TaskRegistry()
    for module in pkgutil.iter_modules(__path__):
        if not module.ispkg:
            continue
        spec_module = importlib.import_module(f"{__name__}.{module.name}.spec")
        task = getattr(spec_module, "TASK", None)
        if not isinstance(task, TaskSpec):
            raise TypeError(f"{spec_module.__name__}.TASK must be a TaskSpec")
        registry.register(task)
    return registry


BUILTIN_TASKS = discover_builtin_tasks()


def get_task(task_id: str):
    """Return one built-in task specification."""

    return BUILTIN_TASKS.get(task_id)


__all__ = ["BUILTIN_TASKS", "discover_builtin_tasks", "get_task"]
