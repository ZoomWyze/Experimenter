"""Task-owned extraction, cartridge and analyzer replay on the shared bench."""

from __future__ import annotations

from .assets import FruitPrepBench


class FruitAminoAcidDiagnosisIsaacScene:
    task_id = "fruit_amino_acid_diagnosis"

    def __init__(self, context):
        from phybench.tasks.titration.isaac_scene import configure_renderer
        configure_renderer()
        self.context = context
        self.root_path = context.root(self.task_id)
        self.bench = FruitPrepBench(context.stage, self.root_path).build()
        self.overview_camera = tuple(self.bench.camera_view("overview"))

    def reset(self):
        self.bench.set_state({})

    def sync(self, scene_state):
        self.bench.set_state(scene_state or {})

    def apply_tool(self, name, arguments, result, scene_state):
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self, view):
        return self.bench.camera_view(view)

    def update_animation(self):
        pass


def create_scene(context):
    return FruitAminoAcidDiagnosisIsaacScene(context)
