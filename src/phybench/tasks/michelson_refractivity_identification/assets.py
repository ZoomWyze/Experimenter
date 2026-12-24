"""Real-scale Michelson bench geometry; live displays are driven only by scene_state."""
from __future__ import annotations
from phybench.labkit.asset_finish import author_apparatus_mesh
from pathlib import Path
import os
from typing import Any
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place
from phybench.labkit.instrument_face import InstrumentFace

BENCH_ORIGIN = (0.0, 0.0, 0.47)
DISPLAY_CENTERS = {
    "pressure_gauge": (-.52, .25, .44),
    "temperature_meter": (-.18, .25, .44),
    "fringe_screen": (.30, .25, .44),
}

class MichelsonRefractivityIdentificationBench:
    def __init__(self, stage, root_path: str, *, texture_dir: str|Path|None=None, texture_resolver=None, quality="realtime"):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage, self.root_path = stage, root_path
        self.bench_path = root_path + "/Bench"
        UsdGeom.Xform.Define(stage, self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.materials = MaterialLibrary(stage, root_path + "/Looks", lambda name: name, quality=quality)
        # Studio passes no exporter directory during runtime discovery. Keep
        # generated display textures in the writable run tree so the source
        # mount can remain read-only in Isaac containers.
        self.instrument_texture_dir = texture_dir or (
            Path(os.environ.get("PHYBENCH_STUDIO_CAPTURE_ROOT", "/workspace/phybench/runs/studio"))
            .parent / "instrument-textures" / "michelson_refractivity_identification"
        )
        self.instrument_texture_resolver = texture_resolver or str

    def _mesh(self, name, data, material):
        return author_apparatus_mesh(self, name, data, material)

    def box(self, name, center, size, material):
        return author_mesh(self.stage, self.bench_path + "/" + name, place(geo.rounded_box(size, .004), *center), material)

    def build(self):
        m = self.materials
        dark=m.preview("Table",(.035,.045,.055),roughness=.32); metal=m.preview("Metal",(.48,.53,.58),metallic=.8,roughness=.24)
        blue=m.preview("Optics",(.03,.15,.28),roughness=.3); red=m.preview("Laser",(.72,.06,.025),roughness=.28); glass=m.preview("Glass",(.25,.6,.8),roughness=.1,clearcoat=.8)
        self.box("Table",(0,0,.025),(1.6,.82,.05),dark)
        self.box("Rail/Base",(0,-.02,.075),(1.25,.06,.05),metal)
        optic=m.preview("BeamSplitter",(.46,.78,.87),opacity=.32,roughness=.08)
        beam=m.preview("Beam",(.8,.045,.016),emissive=(1.4,.012,.002))
        self.box("Laser/Case",(-.62,-.02,.27),(.20,.16,.16),blue)
        self.box("Laser/Seat",(-.58,-.02,.145),(.09,.06,.09),metal)
        self._mesh("Laser/Head",geo.tube([(-.52,-.02,.27),(-.45,-.02,.27)],.024),red)
        self.box("Rail/Cross",(-.20,.005,.075),(.06,.11,.05),metal)
        for j,y in enumerate((.147,-.187)):
            self.box(f"Rail/Branch{j}",(-.20,y,.075),(.06,.174,.05),metal)
        for name,x,y in (("Splitter",-.20,-.02),("Mirror/Fixed",-.20,.16),
                         ("Mirror/Moving",.30,-.02),("Detector",-.20,-.20)):
            self.box(name+"Stand",(x,y,.155),(.032,.032,.11),metal)
            self.box(name+"Foot",(x,y,.107),(.054,.054,.014),blue)
        self._mesh("Splitter/Plate",place(geo.rounded_box((.005,.12,.12),.001),
                   -.20,-.02,.27,rotations=(("z",-45),)),optic)
        self.box("Mirror/Fixed",(-.20,.16,.27),(.12,.014,.12),glass)
        self.box("Mirror/Moving",(.30,-.02,.27),(.014,.12,.12),glass)
        self.box("Detector/Head",(-.20,-.20,.27),(.095,.054,.12),blue)
        self._mesh("OpticalPath/A",geo.tube([(-.45,-.02,.27),(.293,-.02,.27)],.0016),beam)
        self._mesh("OpticalPath/B",geo.tube([(-.20,-.173,.27),(-.20,.153,.27)],.0016),beam)
        self._mesh("GasCell/Body",geo.tube([(-.135,-.02,.27),(.205,-.02,.27)],.042),optic)
        for j,x in enumerate((-.124,.194)):
            ring=geo.lathe([(.026,-.010),(.052,-.010),(.052,.010),(.026,.010)],closed_profile=True)
            self._mesh(f"GasCell/Endcap{j}",place(ring,x,-.02,.27,rotations=(("y",90),)),metal)
            self.box(f"GasCell/Mount{j}",(x,-.02,.1595),(.020,.032,.119),metal)
        from phybench.labkit.laboratory import instrument_base, signal_lead
        instrument_base(self, 1.6,.82,.05)
        signal_lead(self,"Detector",[
            (-.20,-.227,.27),(-.20,-.264,.27),(-.20,-.284,.053),(.67,-.284,.053),
            (.67,.306,.053),(.415,.306,.053),(.415,.306,.44),(.415,.275,.44)])
        for j,(x,tx) in enumerate(((-.124,-.46),(.194,-.112))):
            y=.365-.025*j
            signal_lead(self, f"Transducer{j}",[
                (x,.031,.27),(x,.065,.27),(x,.096,.053),(x+.034,.122,.053),(x+.034,y,.053),(tx,y,.053),
                (tx,y,.40),(tx,.2709,.40)],color=(.09,.18,.20))
        # Fine pitch adjusters and retaining plates on the backs of the mirrors.
        self.box("Mirror/RearX",(.316,-.02,.27),(.018,.128,.128),blue)
        self.box("Mirror/RearY",(-.20,.176,.27),(.128,.018,.128),blue)
        for j,(u,v) in enumerate(((-.04,.04),(.04,.04),(-.04,-.04))):
            for axis,pt,end in (("X",(.325,-.02+u,.27+v),(.358,-.02+u,.27+v)),
                                ("Y",(-.20+u,.185,.27+v),(-.20+u,.215,.27+v))):
                self._mesh(f"Mirror/Thumb{axis}{j}",geo.tube([pt,end],.009,segments=20),metal)
        from phybench.labkit.precision_hardware import fluted_drum, collar
        for k,(u,v) in enumerate(((-.04,.04),(.04,.04),(-.04,-.04))):
            for side,position,axis in (
                ("X",(.358,-.02+u,.27+v),("y",90)),
                ("Y",(-.20+u,.215,.27+v),("x",-90)),
            ):
                self._mesh(f"Mirror/Adjuster{side}{k}",place(fluted_drum(.014,.017),
                           *position,rotations=(axis,)),dark)
        for j,x in enumerate((-.514,-.481)):
            self._mesh(f"Laser/Ring{j}",place(collar(.024,.031,.011),
                       x,-.02,.27,rotations=(("y",90),)),metal)
        self._mesh("Detector/Objective",place(collar(.014,.036,.031),
                   -.20,-.173,.27,rotations=(("x",-90),)),dark)
        self._mesh("Detector/Rim",place(collar(.014,.037,.005),
                   -.20,-.142,.27,rotations=(("x",-90),)),metal)
        for i in range(8):
            self.box(f"Laser/Vent{i}",(-.675+i*.014,-.1005,.29),(.005,.0015,.065),dark)
        # Keep displays above the optical components rather than behind them.
        for view, (x, y, z) in DISPLAY_CENTERS.items():
            self.box(view + "/Support", (x, y+.016, (.05+z)/2), (.018,.018,z-.05), metal)
            self.box(view + "/Foot",(x,y+.016,.057),(.16,.094,.014),blue)
        self.pressure_face=InstrumentFace(self,"PressureGauge",DISPLAY_CENTERS["pressure_gauge"],.24,"PRESSURE kPa",("80.0",))
        self.temperature_face=InstrumentFace(self,"TemperatureMeter",DISPLAY_CENTERS["temperature_meter"],.24,"TEMPERATURE C",("20.0",))
        self.fringe_face=InstrumentFace(self,"FringeScreen",DISPLAY_CENTERS["fringe_screen"],.32,"FRINGE COUNTER",("AWAIT SAMPLE",))
        UsdLux.DomeLight.Define(self.stage,self.root_path+"/Sky").CreateIntensityAttr(650)
        light=UsdLux.RectLight.Define(self.stage,self.root_path+"/Softbox"); light.CreateIntensityAttr(1800); light.CreateWidthAttr(1.4); light.CreateHeightAttr(.8); UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0,-.45,1.55))
        self.set_state({}); return self

    def set_state(self, state: dict[str,Any]):
        p=float(state.get("pressure_kpa",80.0)); reading=(state.get("readings") or [None])[-1]
        self.pressure_face.set((f"{p:.1f} kPa",))
        if not reading:
            self.temperature_face.set(("-- C",))
            self.fringe_face.set(("AWAIT SAMPLE",))
            return
        t = float(reading["temperature_c"])
        self.temperature_face.set((f"{t:.1f} C",))
        self.fringe_face.set((f"P {float(reading['pressure_kpa']):.1f} kPa",
                              f"T {t:.1f} C", f"N {float(reading['fringe_count']):.2f}"))

    def camera_view(self, view):
        if view == "overview": return ([0.0,-1.65,1.45],[0.0,-.02,.80])
        centers=DISPLAY_CENTERS
        if view in centers:
            x,y,z=centers[view]; z += BENCH_ORIGIN[2]; return ([x,y-.54,z],[x,y,z])
        raise ValueError(f"unknown michelson camera view: {view}")

__all__=["BENCH_ORIGIN","MichelsonRefractivityIdentificationBench"]
