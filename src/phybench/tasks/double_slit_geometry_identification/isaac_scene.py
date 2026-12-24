"""Task-owned Isaac scene for the Double-Slit Separation, Slit Width, and Missing-Order Identification task.

Agent Studio's Isaac runtime builds every registered task's scene when it starts, under
``/World/Experiments/double_slit_geometry_identification``, and shows one at a time. An exception here stops the runtime for
every task, so check the scene in a separate Isaac instance first (docs/adding-an-experiment.md).
The lab's scene_state() is the only input: the scene draws it and never computes results.
"""

from __future__ import annotations

from typing import Any

from .assets import DoubleSlitGeometryIdentificationBench


class DoubleSlitGeometryIdentificationIsaacScene:
    task_id = "double_slit_geometry_identification"

    def __init__(self, context):
        self.context = context
        self.root_path = context.root(self.task_id)
        self.bench = DoubleSlitGeometryIdentificationBench(context.stage, self.root_path).build()
        self.overview_camera = tuple(self.bench.camera_view("overview"))
        self.reset()

    def reset(self) -> None:
        self.bench.set_state({})

    def sync(self, scene_state: dict[str, Any]) -> None:
        self.bench.set_state(dict(scene_state or {}))

    def apply_tool(self, name: str, arguments: dict[str, Any], result: dict[str, Any], scene_state: dict[str, Any]) -> None:
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self, view: str):
        return self.bench.camera_view(view)

    def update_animation(self) -> None:
        return None

    # Sequence captures (capture_mode "sequence") also need these three methods; see
    # phybench.tasks.gravity.isaac_scene for a falling apple replayed frame by frame.
    #   def begin_capture_replay(self) -> None: ...
    #   def capture_at(self, time_s: float) -> None: ...   # pose every moving part at time_s
    #   def end_capture_replay(self) -> None: ...


def create_scene(context):
    return DoubleSlitGeometryIdentificationIsaacScene(context)
