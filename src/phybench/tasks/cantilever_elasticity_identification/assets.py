"""Rebuildable metre-unit beam apparatus; displayed events are the only readout source."""
from phybench.labkit.asset_finish import author_apparatus_mesh
from pathlib import Path
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place
from phybench.labkit.instrument_face import InstrumentFace

BENCH_ORIGIN = (0., 0., .47)


class CantileverElasticityIdentificationBench:
    def __init__(self, stage, root_path, *, texture_dir=None, texture_resolver=None, quality="realtime"):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage, self.root_path = stage, root_path
        self.bench_path = root_path + "/Bench"
        UsdGeom.Xform.Define(stage, self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.materials = MaterialLibrary(stage, root_path + "/Looks", str, quality=quality)
        if texture_dir is not None:
            self.instrument_texture_dir = Path(texture_dir)
            self.instrument_texture_resolver = texture_resolver or str

    def _mesh(self, name, data, material):
        return author_apparatus_mesh(self, name, data, material)

    def box(self, name, center, size, mat):
        return self._mesh(name, place(geo.rounded_box(size, min(size) / 8), *center), mat)

    def build(self):
        m = self.materials
        steel = m.preview("Steel", (.60, .64, .67), metallic=.8, roughness=.3)
        blue = m.preview("Fixture", (.06, .16, .28), roughness=.4)
        black = m.preview("Rubber", (.03, .035, .04))
        self.box("Base", (0, .02, .015), (.70, .48, .03), blue)
        self.box("Clamp/LowerJaw", (-.14, 0, .10), (.08, .065, .15), steel)
        self.box("Clamp/UpperJaw", (-.14, 0, .188), (.08, .065, .022), steel)
        self.box("Clamp/Screw", (-.14, 0, .225), (.012, .012, .065), black)
        self.box("Clamp/Handle", (-.14, 0, .255), (.07, .012, .012), steel)
        self.beam = self.box("Beam/Strip", (0, 0, .178), (.22, .02, .002), steel)
        self.tip = UsdGeom.Xform.Define(self.stage, self.bench_path + "/Tip")
        self.tip_op = self.tip.AddTranslateOp()
        self.box("Tip/LoadHook", (0, 0, .15), (.008, .008, .055), steel)
        self.box("Tip/LoadCell", (0, 0, .10), (.035, .035, .045), blue)
        self.gauge = UsdGeom.Xform.Define(self.stage, self.bench_path + "/Gauge")
        self.gauge_op = self.gauge.AddTranslateOp()
        self.box("Gauge/Post", (.13, .09, .16), (.015, .015, .29), steel)
        self.box("Gauge/Arm", (.13, .04, .29), (.015, .12, .015), steel)
        # Stationary readout with its own support, independent of the sliding gauge.
        self.box("Readout/Base",(.064,-.046,.034),(.042,.064,.008),black)
        self.box("Readout/Strut",(.064,-.010,.135),(.009,.009,.194),steel)
        self.box("Gauge/Body", (.13, 0, .255), (.075, .035, .075), blue)
        # Probe tip touches the unloaded strip (top z=.179) without an air gap.
        self.box("Gauge/Probe", (.13, 0, .204), (.004, .004, .05), steel)
        self.box("Ruler/Backing", (.01, -.035, .178), (.23, .018, .003), steel)
        for i in range(23):
            self.box(f"Ruler/Tick{i}", (-.10 + i*.01, -.035, .18), (.0005, .015 if i%5==0 else .008, .001), black)
        self.box("Caliper/Beam", (-.17, -.15, .04), (.22, .012, .008), steel)
        for x in (-.25, -.22):
            self.box("Caliper/Jaw" + str(int(abs(x)*100)), (x, -.13, .04), (.007, .045, .008), steel)
        self.box("Caliper/Rest", (-.17, -.15, .033), (.22, .016, .006), black)
        self.faces = {}
        for name, center, title in (("caliper",(-.16,-.19,.095),"CALIPER"),
                                   ("length_scale",(.10,-.18,.095),"FREE LENGTH"),
                                   ("load_cell",(.24,.12,.13),"LOAD CELL"),
                                   ("dial_gauge",(.13,-.022,.255),"DISPLACEMENT")):
            self.faces[name] = InstrumentFace(self, name, center, .14, title, ("NO READING",), emissive=True)
        self.box("load_cell/Housing", (.24,.135,.13), (.155,.025,.085), blue)
        self.box("load_cell/Stand", (.24,.135,.05875), (.07,.04,.0575), steel)
        for name,x in (("caliper",-.16),("length_scale",.10)):
            y = -.175 if name == 'caliper' else -.165
            self.box(name+"/Housing", (x,y,.095), (.15,.025,.08), blue)
            self.box(name+"/Stand", (x,y,.0425), (.06,.035,.025), steel)
        UsdLux.DomeLight.Define(self.stage, self.root_path + "/Sky").CreateIntensityAttr(700)
        self.set_state({})
        return self

    def set_state(self, state):
        length = float(state.get("free_length_mm", 100)) / 1000
        rows = []
        for row in state.get("instrument_records", []):
            rows.append(row)
        latest = {row["instrument"]: row for row in rows}
        displacement = float(state.get("physical_tip_deflection_mm", latest.get("deflection_mm", {}).get("value", 0.))) / 1000 if state.get("load_n",0) else 0.
        clamp_displacement = float(state.get("clamp_tip_deflection_mm", 0.)) / 1000 if state.get("load_n",0) else 0.
        self.tip_op.Set(Gf.Vec3d(-.10+length, 0, -displacement))
        self.gauge_op.Set(Gf.Vec3d(-.10+length-.13, 0, -displacement))
        # The physical strip and contact probe use the scientific geometry; a local
        # dial fault changes only its instrument face, never the beam motion.
        # Rebuild from a reset mesh so repeated sync never accumulates displacement.
        data = place(geo.rounded_box((length,.02,float(state.get("thickness_mm",2))/1000), .0002), -.10+length/2, 0, .178)
        # Display-driven shape only: the scientific model remains outside USD.
        u = (data.points[:, 0] + .10) / length
        data.points[:, 2] -= (displacement-clamp_displacement) * u * u * (3-u) / 2 + clamp_displacement * u
        from phybench.labkit.usd import update_mesh
        update_mesh(self.beam, data)
        # Contact the actual rounded end surface, including thickness changes.
        tip_x = -.10 + length
        tip_surface = max(float(p[2]) for p in data.points if abs(float(p[0])-tip_x) < 1e-5)
        probe = place(geo.rounded_box((.004, .004, .05), .0005),
                      .13, 0, tip_surface + displacement + .025)
        update_mesh(UsdGeom.Mesh(self.stage.GetPrimAtPath(self.bench_path + "/Gauge/Probe")), probe)
        groups = {"caliper":("width_mm","thickness_mm"),"length_scale":("length_mm",),
                  "load_cell":("load_n",),"dial_gauge":("zero_mm","deflection_mm")}
        for name, instruments in groups.items():
            selected = [row for row in rows if row["instrument"] in instruments][-2:]
            self.faces[name].set(tuple(f"{r['value']:.2f} {r['unit']}" for r in selected) or ("NO READING",))

    def camera_view(self, view):
        if view in self.faces:
            return self.faces[view].camera()
        if view not in ("overview", "beam"):
            raise ValueError("unknown cantilever camera view")
        return ([.48,-.68,.98], [0.,0.,.64]) if view == "overview" else ([.18,-.38,.77], [.02,0.,.65])


__all__ = ["BENCH_ORIGIN", "CantileverElasticityIdentificationBench"]
