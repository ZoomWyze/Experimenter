"""Task-owned apparatus, physical readout faces and state-driven geometry."""
from phybench.labkit.asset_finish import author_apparatus_mesh
from pathlib import Path
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place
from phybench.labkit.instrument_face import InstrumentFace

BENCH_ORIGIN = (0., 0., .47)

class RecrystallizationPrepBench:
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

    def box(self, name, center, size, material):
        return self._mesh(name, place(geo.rounded_box(size, min(size)/8), *center), material)

    def solid(self, name, center, radius, height, material):
        return self._mesh(name, place(geo.lathe([(0,0),(radius,0),(radius,height),(0,height)]), *center), material)

    def vessel(self, name, center, radius, height, material):
        wall = .001
        profile = [(0,0),(radius,0),(radius,height),(radius-wall,height),(radius-wall,wall),(0,wall)]
        return self._mesh(name, place(geo.lathe(profile), *center), material)

    def display(self, name, center, width, title):
        self.faces[name] = InstrumentFace(self, name, center, width, title, ("NO READING",), emissive=True)

    def build(self):
        m = self.materials
        self.faces = {}
        steel = m.preview("Steel", (.53,.57,.61), metallic=.85, roughness=.24)
        white = m.preview("Enamel", (.84,.87,.86), roughness=.32)
        dark = m.preview("InstrumentCase", (.035,.09,.15), roughness=.4)
        blue = m.preview("Polypropylene", (.08,.32,.62), roughness=.4)
        glass = m.glass("Borosilicate", thin_walled=False)
        liquid = m.liquid("Solution", (.40,.64,.84))
        self.box("Worktop", (0,.04,.0125), (1.30,.78,.025), white)
        self.box("Background", (0,.44,.34), (1.45,.025,.68), white)
        self.box("Balance/Case",(-.46,-.16,.065),(.24,.19,.08),dark)
        self.solid("Balance/Stem",(-.46,-.13,.105),.019,.005,steel)
        self.solid("Balance/Pan",(-.46,-.13,.11),.065,.009,steel)
        self.vessel("Balance/Dish",(-.46,-.13,.119),.038,.015,glass)
        self.display("balance",(-.46,-.258,.079),.19,"DRY MASS")
        self.box("Hotplate/Base",(-.22,.15,.06),(.20,.20,.07),dark)
        self.solid("Hotplate/Plate",(-.22,.15,.096),.088,.012,steel)
        self._mesh("HeatingFlask/Glass",place(geo.lathe([(0,0),(.035,.006),(.045,.035),(.034,.068),(.013,.09),(.013,.13),(.012,.13),(.012,.09),(.033,.068),(.044,.035),(.034,.007),(0,.001)]),-.22,.15,.108),glass)
        self.box("Thermometer/Foot",(-.31,.273,.0275),(.09,.045,.005),dark)
        self.box("Thermometer/Arm",(-.22,.155,.40),(.013,.21,.013),steel)
        self.box("Thermometer/Bezel",(-.22,.055,.34),(.234,.018,.124),dark)
        self.box("Thermometer/Stand",(-.31,.26,.22),(.012,.012,.38),steel)
        self.box("Thermometer/Clamp",(-.25,.26,.40),(.14,.014,.015),steel)
        self.solid("Thermometer/Probe",(-.22,.16,.17),.003,.23,steel)
        self.display("thermometer",(-.22,.045,.34),.22,"TEMPERATURE")
        self.vessel("HotFilter/Receiver",(.02,.24,.025),.035,.12,glass)
        self._mesh("HotFilter/Funnel",place(geo.lathe([(.004,0),(.004,.035),(.05,.09),(.049,.09),(.003,.036),(.003,0)]),.02,.24,.145),glass)
        self.vessel("Vacuum/Flask",(.17,.22,.025),.041,.13,glass)
        self.solid("Vacuum/Stopper",(.17,.22,.155),.022,.015,dark)
        self.vessel("Buchner/Cup",(.17,.22,.18),.033,.045,white)
        self.solid("Buchner/Stem",(.17,.22,.15),.007,.03,white)
        from phybench.labkit.electrical import rounded_route
        self.box("Vacuum/Pump",(.19,.355,.07),(.12,.10,.09),dark)
        hose=[(.208,.22,.11),(.26,.22,.11),(.264,.276,.065),(.19,.281,.065),(.19,.305,.065)]
        self._mesh("Vacuum/Hose",geo.tube(rounded_route(hose,.024),.005),dark)
        self.box("MeltingPoint/Case",(.05,-.17,.105),(.22,.18,.16),white)
        for i in range(3):
            self.solid(f"MeltingPoint/Capillary{i}",(.01+i*.025,-.13,.185),.001,.06,glass)
        self.display("melting_point",(.05,-.262,.115),.22,"MELTING RANGE")
        self.box("Chromatograph/Case",(.43,.12,.18),(.26,.25,.31),white)
        self.solid("Chromatograph/Column",(.52,.12,.32),.012,.08,steel)
        self.display("chromatography",(.43,-.008,.22),.25,"HPLC / HEADSPACE")
        for name,x in (("Methanol",-.51),("Toluene",-.41)):
            self.vessel(name+"/Bottle",(x,.31,.025),.030,.12,glass)
            self.solid(name+"/Cap",(x,.31,.145),.031,.015,blue)
            self.box(name+"/Clip",(x,.274,.057),(.083,.009,.064),blue)
            InstrumentFace(self,name+"Label",(x,.269,.069),.078,"SOLVENT",(name,))
        self.vessel("Product/Dish",(.35,-.20,.025),.045,.025,glass)
        crystal = m.preview("Crystals",(.93,.94,.90),roughness=.55)
        group = UsdGeom.Xform.Define(self.stage,self.bench_path+"/Product/Crystals")
        self.crystal_scale = group.AddScaleOp()
        for i in range(12):
            self.box(f"Product/Crystals/Grain{i}",(.33+(i%4)*.012,-.21+(i//4)*.012,.031),(.01,.008,.004),crystal)
        self.build_lights()
        self.set_state({})
        for view in ('overview', 'balance', 'thermometer', 'melting_point', 'chromatography'):
            eye, target = self.camera_view(view)
            camera = UsdGeom.Camera.Define(self.stage, self.root_path + "/Cameras/" + view)
            camera.CreateFocalLengthAttr(35.)
            camera.CreateClippingRangeAttr(Gf.Vec2f(.01,100))
            UsdGeom.Xformable(camera).AddTransformOp().Set(Gf.Matrix4d().SetLookAt(Gf.Vec3d(*eye), Gf.Vec3d(*target), Gf.Vec3d(0,0,1)).GetInverse())
        return self

    def build_lights(self):
        UsdLux.DomeLight.Define(self.stage, self.root_path + "/Lights/Environment").CreateIntensityAttr(1100.)
        for name, pos, power in (("Key",(-.35,-.2,1.1),3800.),("Fill",(.5,.12,.85),1800.)):
            lamp = UsdLux.RectLight.Define(self.stage,self.root_path + "/Lights/" + name)
            lamp.CreateWidthAttr(.8)
            lamp.CreateHeightAttr(.6)
            lamp.CreateIntensityAttr(power)
            UsdGeom.Xformable(lamp).AddTranslateOp().Set(Gf.Vec3d(pos[0],pos[1],pos[2]+.47))

    def set_state(self, state):
        records = state.get("instrument_records", [])
        labels = {'residue_mass_g': 'Res', 'product_mass_g': 'Prod', 'temperature_c': 'T', 'melting_onset_c': 'On', 'melting_clear_c': 'Clr', 'purity_fraction': 'P', 'headspace_area':'GC', 'residual_solvent_fraction':'Solv'}
        for view, instruments in {'balance': ('residue_mass_g', 'product_mass_g'), 'thermometer': ('temperature_c',), 'melting_point': ('melting_onset_c', 'melting_clear_c'), 'chromatography': ('purity_fraction','headspace_area','residual_solvent_fraction')}.items():
            selected = [r for r in records if r['instrument'] in instruments]
            if selected:
                latest=max(r['sequence'] for r in selected)
                selected=[r for r in selected if r['sequence']==latest]
            digits={k:(1 if k.endswith('_c') else 5 if k=='residual_solvent_fraction' else 0 if k=='headspace_area' else 4) for k in labels}
            lines = [f"{labels[r['instrument']]} {r['value']:.{digits[r['instrument']]}f} {r['unit']}" for r in selected]
            self.faces[view].set(tuple(lines) or ("NO READING",))
        batches = state.get("batches",[])
        visible = bool(batches and batches[-1]["phase"] in ("collected","washed","drying","dry"))
        self.crystal_scale.Set(Gf.Vec3f(1,1,1 if visible else .0001))

    def camera_view(self, view):
        if view in self.faces:
            return self.faces[view].camera()
        if view != "overview":
            raise ValueError("unknown apparatus view")
        return ([1.05,-1.45,1.55],[0,.02,.63])
