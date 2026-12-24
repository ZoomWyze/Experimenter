"""Task-owned Isaac scene for coffee-cup calorimetry."""

from __future__ import annotations

import os
from typing import Any

from .assets import CalorimetryBench  # noqa: F401  (pxr is available inside Kit)


class CalorimetryIsaacScene:
    """Thermometer position, column height, poured cylinders and lid from private lab state."""

    task_id = "calorimetry"

    def __init__(self, context):
        self.context = context
        self.root_path = context.root(self.task_id)
        quality = os.environ.get("PHYBENCH_CALORIMETRY_RENDER_QUALITY", "realtime").strip().lower() or "realtime"
        self.bench = CalorimetryBench(context.stage, self.root_path, quality=quality).build()
        self.overview_camera = tuple(self.bench.camera_view("overview"))
        self.reset()

    def reset(self) -> None:
        self.bench.set_state("calorimeter", 22.0, mixed=False)

    def sync(self, scene_state: dict[str, Any]) -> None:
        if not scene_state:
            self.reset()
            return
        self.bench.set_state(
            str(scene_state.get("thermometer_in") or "calorimeter"),
            float(scene_state.get("temperature_c") or 22.0),
            mixed=bool(scene_state.get("mixed")),
        )

    def apply_tool(self, name, arguments, result, scene_state) -> None:
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self, view: str):
        return self.bench.camera_view(view)

    def update_animation(self) -> None:
        return None


def create_scene(context):
    return CalorimetryIsaacScene(context)
