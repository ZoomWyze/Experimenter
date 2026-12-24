"""Renderer-only Isaac plugin mounted for the two native J01 apparatus variants."""
from pxr import UsdGeom

TASK = __package__.split(".")[-1]
PHOTO = "photoelectric_effect_identification"
CUP = "calorimeter_fault_diagnosis"


class NativeScene:
    task_id = TASK

    def __init__(self, context):
        self.root_path = context.root(TASK)
        if TASK == PHOTO:
            from .assets import PhotoelectricEffectBench
            self.bench = PhotoelectricEffectBench(context.stage, self.root_path).build()
        elif TASK == CUP:
            from .assets import CalorimeterFaultDiagnosisBench
            self.bench = CalorimeterFaultDiagnosisBench(context.stage, self.root_path).build()
            # The V2 lumped thermal model has no water mass or reference bath.
            UsdGeom.Imageable(self.bench.mixed_liquid).MakeInvisible()
            self.bench.bath_face.set(["OFFLINE"])
            self.bench.service.set(["PROBE", "HEATING TEST"])
        else:
            raise ValueError("unsupported native scene")
        self.overview_camera = self.camera_view("overview")
        self.reset()

    def reset(self):
        if TASK == PHOTO:
            for face in self.bench.faces.values():
                face.set(["NO DATA"])
        else:
            self.bench.digital.set(["NO DATA"])
            self.bench.power_face.set(["NO DATA"])

    def sync(self, scene_state):
        if not scene_state:
            self.reset()
            return
        if TASK == PHOTO:
            if scene_state["unit"] != "rel":
                raise ValueError("photocurrent unit")
            self.bench.set_state(scene_state)
            current = next(x["value"] for x in scene_state["displayed"] if x["instrument"] == "photocurrent")
            self.bench.faces["ammeter"].set([f"I = {current:.3f} rel", "relative scale", "photocurrent"])
        else:
            if scene_state["unit"] != "degC":
                raise ValueError("probe unit")
            self.bench.digital.set([f"{scene_state['temperature_c']:.2f} degC",
                                    f"t = {scene_state['seconds']:.0f} s"])
            self.bench.power_face.set([f"P = {scene_state['power_w']:.2f} W", "MASS N/A"])

    def apply_tool(self, name, arguments, result, scene_state):
        if result.get("success"):
            self.sync(scene_state)

    def camera_view(self, view):
        return self.bench.camera_view(view)

    def update_animation(self):
        pass


def create_scene(context):
    return NativeScene(context)
