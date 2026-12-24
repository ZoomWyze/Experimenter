"""Discovery and validation for task-owned robot-free experiment plugins."""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any, Callable

from phybench.tasks import BUILTIN_TASKS


@dataclass(frozen=True)
class RobotFreePlugin:
    task_id: str
    create_lab: Callable[..., Any]
    create_visual_lab: Callable[..., Any] | None
    reference_solve: Callable[..., dict[str, Any]]
    evaluate_episode: Callable[..., dict[str, Any]]


def discover_robot_free_plugins() -> dict[str, RobotFreePlugin]:
    """Load optional ``phybench.tasks.<id>.robot_free`` implementations."""

    discovered: dict[str, RobotFreePlugin] = {}
    for task_id in BUILTIN_TASKS.ids():
        module_name = f"phybench.tasks.{task_id}.robot_free"
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:
                continue
            raise
        members = {
            name: getattr(module, name, None)
            for name in ("create_lab", "reference_solve", "evaluate_episode")
        }
        missing = [name for name, value in members.items() if not callable(value)]
        if missing:
            raise TypeError(f"{module_name} is missing callable(s): {', '.join(missing)}")
        create_visual_lab = getattr(module, "create_visual_lab", None)
        if create_visual_lab is not None and not callable(create_visual_lab):
            raise TypeError(f"{module_name}.create_visual_lab must be callable")
        discovered[task_id] = RobotFreePlugin(
            task_id=task_id,
            create_visual_lab=create_visual_lab,
            **members,
        )
    return discovered


ROBOT_FREE_PLUGINS = discover_robot_free_plugins()


def get_robot_free_plugin(task_id: str) -> RobotFreePlugin:
    try:
        return ROBOT_FREE_PLUGINS[task_id]
    except KeyError as exc:
        available = ", ".join(ROBOT_FREE_PLUGINS) or "none"
        raise ValueError(
            f"task {task_id!r} has no robot-free plugin; available: {available}"
        ) from exc


__all__ = [
    "ROBOT_FREE_PLUGINS",
    "RobotFreePlugin",
    "discover_robot_free_plugins",
    "get_robot_free_plugin",
]
