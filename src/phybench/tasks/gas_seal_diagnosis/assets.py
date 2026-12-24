"""Independent thermostated piston cell, absolute gauge and service cartridge."""
from phybench.labkit.asset_finish import author_apparatus_mesh
import math
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace

ORIGIN = (0,0,.47)
# Cell cross-section 10 cm2: 1 mL corresponds to 1 mm of piston travel.
CELL_AREA_M2 = .001
CELL_RADIUS_M = math.sqrt(CELL_AREA_M2/math.pi)


class GasSealDiagnosisBench:
    def __init__(self,stage,root_path,**kwargs):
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
        return self._mesh(name,place(geo.rounded_box(size,.002),*center),mat)

    def cylinder(self,name,center,radius,height,mat):
        return self._mesh(name,place(geo.lathe([(0,-height/2),(radius,-height/2),
                          (radius,height/2),(0,height/2)],segments=48),*center),mat)

    def build(self):
        m = self.materials
        self.steel = m.preview('Steel',(.6,.65,.68),metallic=.85,roughness=.25)
        blue = m.preview('ThermostatBlue',(.04,.23,.32),roughness=.35)
        dark = m.preview('Rubber',(.04,.045,.05),roughness=.6)
        brass = m.preview('Brass',(.65,.45,.17),metallic=.8,roughness=.3)
        self.box('Table',(0,0,.02),(1.05,.78,.04),dark)
        from phybench.labkit.laboratory import instrument_base
        instrument_base(self, 1.05,.78,.04)
        self.box('Thermostat/Base',(-.18,0,.07),(.34,.32,.06),blue)
        # Metal half jacket leaves the calibrated piston and scale visible from the front.
        self.box('Thermostat/BackJacket',(-.18,.045,.24),(.13,.04,.30),blue)
        self.cylinder('Cell/Bottom',(-.18,0,.0925),.027,.015,self.steel)
        self.cylinder('Cell/Top',(-.18,0,.335),.027,.015,self.steel)
        for i,x in enumerate((-.215,-.145)):
            self.cylinder(f'Frame/TieRod{i}',(x,.015,.22),.003,.24,self.steel)
        self.box("Frame/Bridge",(-.18,.015,.345),(.083,.014,.01),self.steel)
        self.box("Scale/Spine",(-.14,-.020,.21),(.024,.005,.22),dark)
        self.box("Service/Foot",(.04,-.11,.05),(.055,.065,.02),dark)
        self._mesh("Service/Pin",geo.tube([(.04,-.145,.12),(.04,-.155,.12)],.004),self.steel)
        self.box("Gauge/Foot",(.21,.08,.0775),(.22,.095,.075),dark)
        self.box("ServiceLabel/Foot",(.20,-.15,.045),(.22,.065,.01),dark)
        # A single closed wall shell, without nested liquid or a second glass shell.
        glass = m.glass('Borosilicate')
        r = CELL_RADIUS_M
        shell = geo.lathe([(r+.002,0),(r+.002,.22),(r,.22),(r,0)],segments=64)
        self._mesh('Cell/GlassWall',place(shell,-.18,0,.11),glass)
        self.piston = UsdGeom.Xform.Define(self.stage,self.bench_path+'/Piston')
        self.piston_op = self.piston.AddTranslateOp()
        self.cylinder('Piston/Head',(-.18,0,0),r-.0003,.008,self.steel)
        self.cylinder('Piston/Seal',(-.18,0,-.002),r,.002,dark)
        self.cylinder('Piston/Rod',(-.18,0,.10),.004,.20,self.steel)
        self.box('Piston/Handle',(-.18,0,.20),(.10,.025,.02),dark)
        for i in range(0,201,5):
            self.box(f'Scale/Tick{i}',(-.14,-.023,.11+i*.001),(.018 if i%10==0 else .009,.001,.0006),self.steel)
        self.box('Gauge/Case',(.21,.08,.24),(.32,.12,.25),blue)
        self.gauge = InstrumentFace(self,'Gauge',(.21,.012,.26),.30,'ABSOLUTE PRESSURE',('NO SAMPLE',))
        self.box('Encoder/Case',(-.18,-.19,.12),(.30,.07,.16),blue)
        self.encoder = InstrumentFace(self,'Encoder',(-.18,-.231,.13),.28,'PISTON ENCODER',('NO SAMPLE','Dead volume +10 mL'))
        self.box('Service/Cartridge',(.04,-.11,.10),(.055,.07,.08),brass)
        self.seal = UsdGeom.Xform.Define(self.stage,self.bench_path+'/Service/SealIndicator')
        self.seal.AddTranslateOp().Set(Gf.Vec3d(.04,-.155,.12))
        self.seal_op = self.seal.AddRotateZOp()
        self.box('Service/SealIndicator/Tab',(0,0,0),(.045,.008,.012),dark)
        self.valve = UsdGeom.Xform.Define(self.stage,self.bench_path+'/IsolationValve')
        self.valve.AddTranslateOp().Set(Gf.Vec3d(.09,-.04,.13))
        self.valve_op = self.valve.AddRotateZOp()
        self.cylinder('IsolationValve/Stem',(0,0,0),.006,.05,brass)
        self.box('IsolationValve/Handle',(0,0,.03),(.065,.012,.009),dark)
        self._mesh('Plumbing/PressureLine',geo.tube([(-.18,.015,.105),(-.10,.015,.105),
                   (.09,-.04,.105),(.21,.08,.14)],.003,segments=12),brass)
        self.cylinder("Thermometer/Sleeve",(-.23,0,.11),.005,.02,brass)
        self.cylinder('Thermometer/Probe',(-.23,0,.23),.002,.22,self.steel)
        self.box('ServiceLabel/Case',(.20,-.15,.13),(.27,.07,.16),blue)
        self.status = InstrumentFace(self,'ServiceLabel',(.20,-.19,.13),.25,'SEAL SERVICE',('ISOLATION CLOSED','DIAGNOSIS'))
        UsdLux.DomeLight.Define(self.stage,self.root_path+'/Sky').CreateIntensityAttr(700)
        light = UsdLux.RectLight.Define(self.stage,self.root_path+'/Softbox')
        light.CreateIntensityAttr(1300)
        light.CreateWidthAttr(1.)
        light.CreateHeightAttr(.8)
        UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0,-.2,1.7))
        self.set_state({})
        return self

    def set_state(self,state):
        self.piston_op.Set(Gf.Vec3d(0,0,.114+state.get('scale_setting_ml',150)*.001))
        # Valve rotates about its stem, preserving its position in the cell frame.
        self.valve_op.Set(0 if state.get('valve','closed')=='closed' else 90)
        compression = state.get('seal_compression')
        self.seal_op.Set(360*compression if compression is not None else 0)
        rows = {r['instrument']:r for r in state.get('instrument_records',[])}
        if rows:
            self.gauge.set((f"P = {rows['pressure_kpa']['value']:.1f} kPa",
                            f"T = {rows['temperature_c']['value']:.1f} degC",
                            f"t = {rows['elapsed_s']['value']:.0f} s"))
            self.encoder.set((f"Scale = {rows['volume_ml']['value']:.0f} mL",'Dead volume +10 mL'))
        else:
            self.gauge.set(('NO SAMPLE',))
            self.encoder.set(('NO SAMPLE','Dead volume +10 mL'))
        self.status.set((f"ISOLATION {state.get('valve','closed').upper()}",
                         f"COMPRESSION {compression:.2f}" if compression is not None else 'ORIGINAL SEAL',
                         state.get('phase','diagnosis').upper()))

    def camera_view(self,view):
        if view in ('pressure_gauge','gas_thermometer','timer'):
            eye, target = self.gauge.camera()
            eye[2] += .105
            return eye, target
        if view=='volume_scale':
            return self.encoder.camera()
        return ([.85,-1.15,1.18],[-.02,0,.68])
