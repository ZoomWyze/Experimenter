"""Task-owned Isaac scene for the EMF / internal-resistance bench."""

from __future__ import annotations

import os
from typing import Any

from .assets import CircuitBench  # noqa: F401  (pxr is available inside Kit)


class CircuitIsaacScene:
    """Meters, switch and rheostat synchronized from private lab state.

    Needles are set directly to their settled positions so that every capture shows
    a steady reading.
    """

    task_id = "circuit"

    def __init__(self, context):
        self.context = context
        self.root_path = context.root(self.task_id)
        quality = os.environ.get("PHYBENCH_CIRCUIT_RENDER_QUALITY", "realtime").strip().lower() or "realtime"
        self.bench = CircuitBench(context.stage, self.root_path, quality=quality).build()
        self.overview_camera = tuple(self.bench.camera_view("overview"))
        self.reset()

    def reset(self) -> None:
        self.bench.set_switch(False)
        self.bench.set_rheostat(0.5)
        self.bench.set_needles(0.0, 0.0)

    def sync(self, scene_state: dict[str, Any]) -> None:
        if not scene_state:
            self.reset()
            return
        self.bench.set_switch(bool(scene_state.get("switch_closed")))
        self.bench.set_rheostat(float(scene_state.get("rheostat_fraction") or 0.0))
        self.bench.set_needles(float(scene_state.get("voltage_v") or 0.0), float(scene_state.get("current_a") or 0.0))

    def apply_tool(self, name, arguments, result, scene_state) -> None:
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self, view: str):
        return self.bench.camera_view(view)

    def update_animation(self) -> None:
        return None


def create_scene(context):
    return CircuitIsaacScene(context)
