from .assets import AcidBaseLiquidLiquidExtractionBench


class AcidBaseLiquidLiquidExtractionScene:
    task_id = "acid_base_liquid_liquid_extraction"

    def __init__(self, context):
        self.root_path = context.root(self.task_id)
        self.bench = AcidBaseLiquidLiquidExtractionBench(context.stage,self.root_path).build()
        self.overview_camera = self.bench.camera_view("overview")

    def reset(self):
        self.bench.set_state({})

    def sync(self, state):
        self.bench.set_state(state)

    def apply_tool(self,name,arguments,result,scene_state):
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self,view):
        return self.bench.camera_view(view)

    def update_animation(self):
        pass


def create_scene(context):
    return AcidBaseLiquidLiquidExtractionScene(context)
