"""Independent metre-scale optical string rail; analytical state is the only driver."""
from phybench.labkit.asset_finish import author_apparatus_mesh
from PIL import Image
from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdShade
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place, update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from .textures import phase_texture

ORIGIN = (0,0,.47)


class StringResonanceIdentificationBench:
    def __init__(self, stage, root_path, **kwargs):
        self.surface_texture_dir = kwargs.get('texture_dir')
        self.surface_texture_resolver = kwargs.get('texture_resolver') or str
        if self.surface_texture_dir is not None:
            self.instrument_texture_dir = self.surface_texture_dir
            self.instrument_texture_resolver = self.surface_texture_resolver
        self.stage,self.root_path = stage,root_path
        self.bench_path = root_path+'/Bench'
        UsdGeom.Xform.Define(stage,self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*ORIGIN))
        self.materials = MaterialLibrary(stage,root_path+'/Looks',lambda name: name,quality=kwargs.get('quality','realtime'))

    def _mesh(self,name,data,material,**kwargs):
        return author_apparatus_mesh(self, name, data, material, **kwargs)

    def box(self,name,center,size,mat):
        return self._mesh(name,place(geo.rounded_box(size,.003),*center),mat)

    def build(self):
        m = self.materials
        self.steel = m.preview('Aluminium',(.55,.60,.65),metallic=.8,roughness=.26)
        dark = m.preview('Carbon',(.045,.055,.065),roughness=.38)
        blue = m.preview('OpticsBlue',(.025,.16,.34),roughness=.35)
        red = m.preview('Signal',(.8,.12,.035),roughness=.4)
        self.box('Table',(0,0,.02),(1.65,.90,.04),dark)
        for i,y in enumerate((-.18,-.08)):
            self.box(f'Rail{i}',(0,y,.095),(1.28,.025,.04),self.steel)
        self.box('Driver/Base',(-.55,-.13,.08),(.12,.18,.08),blue)
        self.box('Driver/Coil',(-.55,-.13,.16),(.085,.08,.08),dark)
        self.box('Driver/FixedNode',(-.5,-.13,.21),(.012,.035,.04),self.steel)
        self.box("Driver/Chuck",(-.505,-.13,.185),(.02,.03,.026),self.steel)
        self.box("Ruler/Backing",(0,-.222,.1115),(1.02,.045,.010),dark)
        for i,x in enumerate((-.45,.55)):
            self.box(f"Bed/Foot{i}",(x,-.13,.0575),(.05,.145,.035),dark)
        from phybench.labkit.laboratory import instrument_base, signal_lead
        instrument_base(self, 1.65,.90,.04)
        signal_lead(self, "Drive",[
            (-.70,.25,.22),(-.772,.25,.22),(-.79,.19,.043),(-.79,-.13,.043),
            (-.682,-.13,.043),(-.66,-.13,.088),(-.61,-.13,.088)])
        self.drive_slide = UsdGeom.Xform.Define(self.stage,self.bench_path+'/PointDrive')
        self.drive_slide_op = self.drive_slide.AddTranslateOp()
        self.box("PointDrive/Mount",(0,-.13,.1275),(.04,.128,.025),self.steel)
        self.box('PointDrive/Coil',(0,-.13,.17),(.035,.045,.06),blue)
        self.box('PointDrive/Pin',(0,-.13,.215),(.002,.002,.03),self.steel)
        self.carriage = UsdGeom.Xform.Define(self.stage,self.bench_path+'/Carriage')
        self.carriage_op = self.carriage.AddTranslateOp()
        self.box('Carriage/Slider',(0,-.13,.1525),(.085,.16,.075),blue)
        self.box('Carriage/FixedNode',(0,-.13,.21),(.012,.035,.04),self.steel)
        self.box('Carriage/LoadCell',(.065,-.13,.16),(.055,.055,.05),red)
        for i in range(101):
            self.box(f'Ruler/Tick{i}',(-.5+i*.01,-.228,.117),(.0006,.025 if i%10==0 else .012,.001),self.steel)
        # Camera bridge and real optical heads are separate from the drive/force instrument.
        for i,x in enumerate((-.72,.72)):
            self.box(f'CameraBridge/Post{i}',(x,.10,.565),(.025,.025,1.05),self.steel)
        self.box('CameraBridge/Crossbar',(0,.10,1.09),(1.47,.03,.03),self.steel)
        for i,x in enumerate((-.30,.30)):
            self.box(f'CameraBridge/Boom{i}',(x,-.0225,1.0875),(.028,.215,.015),self.steel)
            self.box(f'CameraBridge/Head{i}',(x,-.13,1.05),(.08,.12,.06),blue)
        self.box('Generator/Case',(-.55,.25,.22),(.30,.13,.25),blue)
        self.box('Generator/Stand',(-.55,.27,.07375),(.05,.045,.0675),self.steel)
        self.generator = InstrumentFace(self,'Generator',(-.55,.178,.25),.28,'DRIVE / FORCE / LENGTH',('NO SAMPLE',),emissive=True)
        self.phases = {}
        for phase,x in ((0,-.12),(90,.40)):
            self.box(f'Phase{phase}/Stand',(x,.29,.255),(.035,.04,.43),self.steel)
            self.box(f'Phase{phase}/Case',(x,.27,.55),(.46,.065,.54),dark)
            face = InstrumentFace(self,f'Phase{phase}',(x,.23,.55),.44,'PHASE CAMERA',(),emissive=True)
            # Replace the default 2:1 face with a 1600:1800 portrait face.
            mesh = UsdGeom.Mesh(self.stage.GetPrimAtPath(self.bench_path+f'/Phase{phase}/Display'))
            data = place(geo.quad(.44,.495),x,.23,.55,rotations=(('x',90),))
            update_mesh(mesh,data)
            self.phases[phase] = face
        self.curve = UsdGeom.BasisCurves.Define(self.stage,self.bench_path+'/String/LiveProfile')
        self.curve.CreateTypeAttr('linear')
        self.curve.CreateCurveVertexCountsAttr([25])
        self.curve.CreateWidthsAttr([.0008])
        self.curve.SetWidthsInterpolation('constant')
        self.curve.CreateDisplayColorAttr([Gf.Vec3f(.95,.45,.06)])
        UsdShade.MaterialBindingAPI.Apply(self.curve.GetPrim()).Bind(
            m.preview('LiveString',(.95,.45,.06),roughness=.65))
        UsdLux.DomeLight.Define(self.stage,self.root_path+'/Sky').CreateIntensityAttr(700)
        light = UsdLux.RectLight.Define(self.stage,self.root_path+'/Softbox')
        light.CreateIntensityAttr(1400)
        light.CreateWidthAttr(1.4)
        light.CreateHeightAttr(.8)
        UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0,-.3,1.8))
        self.set_state({})
        return self

    def set_state(self,state):
        length = state.get('length_setting_m',.8)
        self.carriage_op.Set(Gf.Vec3d(-.5+length,0,0))
        self.drive_slide_op.Set(Gf.Vec3d(-.5+.12*length,0,0))
        rows = {r['instrument']:r for r in state.get('instrument_records',[])}
        if 'frequency_hz' in rows:
            self.generator.set((f"f = {rows['frequency_hz']['value']:.1f} Hz",
                                f"F = {rows['tension_n']['value']:.2f} N",
                                f"L = {rows['length_m']['value']:.3f} m"))
        else:
            self.generator.set(('NO SAMPLE',))
        profile = state.get('profile')
        y = profile['y0'] if profile else [0.]*25
        self.curve.GetPointsAttr().Set([Gf.Vec3f(-.5+length*i/24,-.13,.23+v*.001) for i,v in enumerate(y)])
        for phase,face in self.phases.items():
            values = profile['y0' if phase==0 else 'y90'] if profile else None
            path = phase_texture(values,phase,profile['sample_id'] if profile else '-')
            with Image.open(path) as image:
                face.set_image(image)

    def camera_view(self,view):
        if view in ('generator','tension_meter','length_scale'):
            return self.generator.camera()
        if view in ('string_phase_0','string_phase_90','string_phase_0_table','string_phase_90_table'):
            phase = 90 if view.startswith('string_phase_90') else 0
            x,y,z = self.phases[phase].center
            if view.endswith('_table'):
                # Frame all 25 tabulated points; the full view retains the plot/header.
                # Keep the sample identity visible above the table in the same texture.
                return ([x,y-.69,z+.47-.064],[x,y,z+.47-.064])
            return ([x,y-.98,z+.47],[x,y,z+.47])
        if view=='string_profile':
            return ([0,-.65,1.03],[0,-.13,.70])
        return ([1.35,-1.85,1.65],[0,.03,.87])
