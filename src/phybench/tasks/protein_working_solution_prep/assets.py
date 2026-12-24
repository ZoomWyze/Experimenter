"""Task-owned apparatus, physical readout faces and state-driven geometry."""
from phybench.labkit.asset_finish import author_apparatus_mesh
from pathlib import Path
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place
from phybench.labkit.instrument_face import InstrumentFace

BENCH_ORIGIN = (0., 0., .47)

class ProteinWorkingSolutionPrepBench:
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
        housing = name.endswith('/Case') or name in ('Supply/Body','Fluxmeter/Body','Workstation/Body','VoltageSupply/Body','LightSource/Body')
        radius = min(.008, min(size)/4) if housing else min(size)/8
        return self._mesh(name,place(geo.rounded_box(size,radius,corner_segments=8 if housing else 5),*center),material)

    def solid(self, name, center, radius, height, material):
        return self._mesh(name, place(geo.lathe([(0,0),(radius,0),(radius,height),(0,height)]), *center), material)

    def vessel(self, name, center, radius, height, material):
        wall = .001
        profile = ([(0,0),(radius,0),(radius,height)] if self.materials.quality == "realtime" else
                   [(0,0),(radius,0),(radius,height),(radius-wall,height),(radius-wall,wall),(0,wall)])
        return author_mesh(self.stage, self.bench_path + "/" + name,
                           place(geo.lathe(profile), *center), material,
                           double_sided=self.materials.quality == "realtime")

    def display(self, name, center, width, title):
        self.faces[name] = InstrumentFace(self, name, center, width, title, ("NO READING",), emissive=True)

    def build(self):
        m = self.materials
        self.faces = {}
        steel = m.brushed_metal("Steel", (.53,.57,.61), metallic=.85, roughness=.24)
        white = m.preview("Enamel", (.84,.87,.86), roughness=.32)
        dark = m.plastic_shell("InstrumentCase", (.035,.09,.15), roughness=.4)
        blue = m.plastic_shell("Polypropylene", (.08,.32,.62), roughness=.4)
        glass = m.glass_window("Borosilicate", depth=.001)
        liquid = m.liquid("Solution", (.40,.64,.84))
        self.box("Worktop", (0,.04,.0125), (1.30,.78,.025), white)
        self.box("Background", (0,.44,.34), (1.45,.025,.68), white)
        self.box("Balance/Case",(-.44,-.10,.065),(.26,.21,.08),dark)
        self.solid("Balance/Stem",(-.44,-.07,.105),.019,.005,steel)
        self.solid("Balance/Pan",(-.44,-.07,.11),.067,.010,steel)
        self.vessel("Balance/WaterCup",(-.44,-.07,.12),.024,.035,glass)
        self.display("balance",(-.44,-.208,.079),.19,"WATER MASS")
        self.box("Spectrophotometer/Case",(.08,.12,.105),(.30,.26,.16),dark)
        self.box("Product/Support",(.56,-.18,.125),(.018,.018,.20),steel)
        self.box("Product/Stand",(.56,-.18,.03),(.071,.09,.01),dark)
        self.box("Spectrophotometer/Socket",(-.015,.12,.195),(.023,.023,.020),steel)
        self.box("Spectrophotometer/Lid",(.12,.16,.19375),(.14,.15,.0175),blue)
        # Open square cuvette: four 1 mm walls and a 1 mm floor, not solid glass.
        self._mesh("Spectrophotometer/Cuvette",
                   place(geo.rectangular_vessel((.012,.012,.04),.001),-.015,.12,.205),glass)
        self.display("spectrophotometer",(.08,-.012,.115),.27,"ABSORBANCE 595 nm")
        self.box("PipetteStand/Base",(-.24,.18,.03875),(.12,.15,.0275),blue)
        self.box("PipetteStand/Upright",(-.24,.24,.18),(.012,.015,.28),steel)
        self.box("PipetteStand/Holder",(-.24,.20,.32),(.085,.1,.012),blue)
        self.solid("Micropipette/Body",(-.24,.16,.18),.012,.14,white)
        self.solid("Micropipette/Plunger",(-.24,.16,.32),.007,.025,blue)
        self._mesh("Micropipette/Tip",place(geo.lathe([(.001,0),(.004,.06),(.0034,.06),(.0005,0)], closed_profile=True),-.24,.16,.12),white)
        # Open rack: walls and individual hollow tips, seated on the worktop.
        self.box("Tips/Box",(-.46,.23,.028),(.13,.13,.008),blue)
        for side,x in (("Left",-.521),("Right",-.399)):
            self.box("Tips/"+side,(x,.23,.052),(.008,.13,.048),blue)
        for side,y in (("Front",.169),("Back",.291)):
            self.box("Tips/"+side,(-.46,y,.052),(.114,.008,.048),blue)
        # The raised lid stands behind the tray, away from the pipette stand.
        self.box("Tips/Lid",(-.46,.298,.126),(.13,.006,.10),blue)
        self._mesh("Tips/Hinge",geo.tube([(-.515,.295,.076),(-.405,.295,.076)],.003,segments=16),steel)
        tip_profile=[(.0007,0),(.0038,.045),(.0038,.05),
                     (.0032,.05),(.0032,.045),(.00035,0)]
        for row in range(8):
            for col in range(12):
                x,y=-.5095+col*.009, .1985+row*.009
                self._mesh(f"Tips/Tip{row:02d}_{col:02d}",
                           place(geo.lathe(tip_profile, segments=16, closed_profile=True),x,y,.033),white)
        # Rails support the collars without filling the hollow tip interiors.
        for row in range(8):
            y=.1985+row*.009
            for edge,offset in enumerate((-.0036,.0036)):
                self.box(f"Tips/Rail{row}_{edge}",(-.46,y+offset,.078),(.114,.0012,.004),blue)
        # Keep both rows of tubes left of the photometer sightline, even
        # when refraction makes an otherwise clear wall distort the digits.
        rack_x = -.145
        self.box("Rack/Base",(rack_x,-.19,.042),(.29,.12,.034),blue)
        for i in range(8):
            x = rack_x + ((i%4)-1.5)*.08
            y = -.22 + (i//4)*.055
            self.vessel(f"Rack/Tube{i}",(x,y,.059),.012,.055,glass)
        for i,(name,title) in enumerate((("BSAStock","BSA"),("Reference","REF"),("Buffer","BUFFER"),("Dye","DYE"))):
            x=.315+i*.093
            r,h=(.025,.08) if name=="Dye" else (.032,.12)
            self.vessel(name+"/Bottle",(x,.25,.255),r,h,blue if name=="Dye" else glass)
            self.solid(name+"/Cap",(x,.25,.255+h),r+.002,.015,blue)
            self.box(name+"/Clip",(x,.211,.278),(.078,.007,.046),steel)
            InstrumentFace(self,name+"Label",(x,.207,.278),.074,"REAGENT",("BSA STOCK" if not i else title,))
        self.vessel("Product/Vessel",(.47,-.14,.025),.022,.10,glass)
        # A calibrated 12 mL cylindrical product receiver; fill follows retained volume.
        group = UsdGeom.Xform.Define(self.stage,self.bench_path+"/Product/Fill")
        group.AddTranslateOp().Set(Gf.Vec3d(.47,-.14,.027))
        self.fill_scale = group.AddScaleOp()
        self.solid("Product/Fill/Liquid",(0,0,0),.020,.0095493,liquid)
        self.display("product",(.47,-.19,.23),.21,"PRODUCT VOLUME")
        self.build_lights()
        self.set_state({})
        for view in ('overview', 'balance', 'spectrophotometer', 'product'):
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
        labels = {'water_mass_mg': 'M', 'absorbance_595': 'A', 'product_volume_ml': 'V'}
        for view, instruments in {'balance': ('water_mass_mg',), 'spectrophotometer': ('absorbance_595',), 'product': ('product_volume_ml',)}.items():
            selected = [r for r in records if r['instrument'] in instruments][-1:]
            digits={'water_mass_mg':1,'absorbance_595':4,'product_volume_ml':3}
            lines = [f"{labels[r['instrument']]} {r['value']:.{digits[r['instrument']]}f} {r['unit']}" for r in selected]
            self.faces[view].set(tuple(lines) or ("NO READING",))
        self.fill_scale.Set(Gf.Vec3f(1,1,max(.0001,float(state.get("product_volume_ml",0)))/12.))

    def camera_view(self, view):
        if view in self.faces:
            return self.faces[view].camera()
        if view != "overview":
            raise ValueError("unknown apparatus view")
        return ([1.05,-1.45,1.55],[0,.02,.63])
