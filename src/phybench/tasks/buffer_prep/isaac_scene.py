"""Task-owned Isaac scene for buffer preparation: the titration bench with an acetic-acid bottle."""

from __future__ import annotations

from phybench.tasks.titration.isaac_scene import TitrationIsaacScene, relabelled_bench
from phybench.tasks.titration.readout_assets import BuretteReadoutMixin

from .model import ACID_ALIQUOT_ML, ACID_LABEL_M, WATER_ML

_LabelledBufferBench = relabelled_bench(
    "buffer_prep",
    {
        "unknown": (
            "ACETIC ACID",
            [f"CH3COOH  {ACID_LABEL_M:.4f} mol/L", f"{ACID_ALIQUOT_ML:.2f} mL aliquots", f"Dilute with {WATER_ML:.0f} mL water"],
            (150, 110, 30),
        ),
    },
)


class BufferBench(BuretteReadoutMixin, _LabelledBufferBench):
    """Readable concave meniscus with the buffer-specific reagent labels."""

    def build(self):
        super().build()
        from phybench.labkit.instrument_face import InstrumentFace
        from phybench.labkit import geometry as geo
        from phybench.labkit.usd import author_mesh,place
        # Closed recirculating microtitration cell beside the existing pH unit.
        material=self.materials.preview('CapacityCase',(.06,.12,.20),roughness=.45)
        author_mesh(self.stage,self.bench_path+'/CapacityCell/Case',
                    place(geo.rounded_box((.26,.12,.18),.008),.51,.0,.15),material)
        from phybench.labkit.laboratory import mount_feet
        mount_feet(self, "CapacityCell", .51, .0, .20, .075, .04, .06)
        self.capacity_face=InstrumentFace(self,'CapacityCell/Readout',(.51,-.066,.17),.25,
                                          'BUFFER CAPACITY',('NO READING',),emissive=True)
        return self

    def camera_view(self,view):
        if view=='capacity':return self.capacity_face.camera()
        return super().camera_view(view)


class BufferPrepIsaacScene(TitrationIsaacScene):
    task_id = "buffer_prep"
    bench_class = BufferBench

    def reset(self):
        super().reset()
        self.bench.capacity_face.set(('NO READING',))

    def sync(self,scene_state):
        super().sync(scene_state)
        value=scene_state.get('capacity_display') if scene_state else None
        event=(scene_state or {}).get('capacity_event')
        self.bench.capacity_face.set((f'{value:.2f} mmol/L/pH',
            f"pH- {event['ph_minus']:.4f}  + {event['ph_plus']:.4f}",
            '+/-0.200 mmol/L') if event else ('NO READING',))


def create_scene(context):
    return BufferPrepIsaacScene(context)
