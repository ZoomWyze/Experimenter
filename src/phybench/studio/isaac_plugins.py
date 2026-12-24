"""Discovery contracts for task-owned Isaac Studio scene plugins.

This module intentionally contains no Isaac imports so discovery semantics can
be unit tested outside Kit. Concrete task modules receive runtime helpers via
``IsaacSceneContext`` and may import Isaac/pxr only when Kit loads them.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any, Callable, Protocol


CameraPose = tuple[list[float], list[float]]


@dataclass(frozen=True)
class IsaacSceneContext:
    stage: Any
    world: Any
    root: Callable[[str], str]
    box: Callable[..., Any]
    sphere: Callable[..., Any]
    cylinder: Callable[..., Any]
    quat_from_z: Callable[[Any], Any]


class IsaacScenePlugin(Protocol):
    task_id: str
    root_path: str
    overview_camera: CameraPose

    def reset(self) -> None: ...

    def sync(self, scene_state: dict[str, Any]) -> None: ...

    def apply_tool(
        self,
        name: str,
        arguments: dict[str, Any],
        result: dict[str, Any],
        scene_state: dict[str, Any],
    ) -> None: ...

    def camera_view(self, view: str) -> CameraPose: ...

    def update_animation(self) -> None: ...


def discover_isaac_scenes(
    task_ids: tuple[str, ...],
    context: IsaacSceneContext,
) -> dict[str, IsaacScenePlugin]:
    """Load optional ``phybench.tasks.<id>.isaac_scene:create_scene`` plugins."""

    scenes: dict[str, IsaacScenePlugin] = {}
    for task_id in task_ids:
        module_name = f"phybench.tasks.{task_id}.isaac_scene"
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name:
                continue
            raise
        factory = getattr(module, "create_scene", None)
        if not callable(factory):
            raise TypeError(f"{module_name}.create_scene must be callable")
        scene = factory(context)
        if getattr(scene, "task_id", None) != task_id:
            raise ValueError(f"Isaac scene plugin id mismatch for {module_name}")
        scenes[task_id] = scene
    return scenes
