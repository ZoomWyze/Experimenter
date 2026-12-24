"""Small explicit registry for built-in and third-party benchmark tasks."""

from __future__ import annotations

from collections.abc import Iterable

from .task import TaskSpec, validate_task_id


class TaskRegistry:
    """Register task specifications without importing Isaac Sim."""

    def __init__(self, tasks: Iterable[TaskSpec] = ()) -> None:
        self._tasks: dict[str, TaskSpec] = {}
        for task in tasks:
            self.register(task)

    def register(self, task: TaskSpec) -> None:
        if task.id in self._tasks:
            raise ValueError(f"task already registered: {task.id}")
        self._tasks[task.id] = task

    def get(self, task_id: str) -> TaskSpec:
        normalized = validate_task_id(task_id)
        try:
            return self._tasks[normalized]
        except KeyError as exc:
            available = ", ".join(self.ids()) or "none"
            raise KeyError(f"unknown task {task_id!r}; available: {available}") from exc

    def ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._tasks))

    def values(self) -> tuple[TaskSpec, ...]:
        return tuple(self._tasks[key] for key in self.ids())
