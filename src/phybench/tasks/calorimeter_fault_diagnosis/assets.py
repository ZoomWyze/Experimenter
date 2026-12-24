"""Calorimetry cup reused with reference bath, heater and digital instruments."""
from pxr import UsdGeom, Gf
import math
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place, update_mesh
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
from phybench.tasks.calorimetry.assets import CalorimetryBench, CUP_BOTTOM_RADIUS, CUP_TOP_RADIUS, CUP_HEIGHT, BENCH_TOP

CUP_RADIAL_SCALE = 1.2  # Task-local 170 mL inner capacity; original bench is unchanged.


class CalorimeterFaultDiagnosisBench(CalorimetryBench):
    def build(self):
        super().build()
        cup = UsdGeom.Xformable(self.stage.GetPrimAtPath(self.bench_path+'/Calorimeter'))
        cup.AddTranslateOp(opSuffix='pivot').Set(Gf.Vec3d(.12,.02,0))
        cup.AddScaleOp().Set(Gf.Vec3f(CUP_RADIAL_SCALE,CUP_RADIAL_SCALE,1))
        cup.AddTranslateOp(opSuffix='pivot',isInverseOp=True)
        # Remove acid/base labels: these vessels now form a reference bath station.
        for name in ('Beakers','Acid','Base','Thermometer'):
            prim = self.stage.GetPrimAtPath(self.bench_path+'/'+name)
            if prim:
                if not prim.GetTypeName():
                    prim.SetTypeName('Xform')
                UsdGeom.Imageable(prim).MakeInvisible()
        blue = self.materials.plastic_shell('ThermalElectronics',(.06,.2,.3),roughness=.4)
        self._mesh('ReferenceBath/Case',place(geo.rounded_box((.18,.15,.10),.008,corner_segments=8),-.44,.06,.09),blue)
        self._mesh('ReferenceBath/Water',place(geo.rounded_box((.16,.13,.002),.001),-.44,.06,.141),self.m['liquid'])
        self._mesh('Heater/Rod',place(geo.lathe([(0,0),(.003,0),(.003,.085),(0,.085)]),.13,.025,.055),self.m['steel'])
        self._mesh('Probe/Rod',place(geo.lathe([(0,0),(.002,0),(.002,.09),(0,.09)]),.11,.02,.05),self.m['steel'])
        self.probe_move = UsdGeom.Xformable(self.stage.GetPrimAtPath(self.bench_path+'/Probe/Rod')).AddTranslateOp()
        self.heater_move = UsdGeom.Xformable(self.stage.GetPrimAtPath(self.bench_path+'/Heater/Rod')).AddTranslateOp()
        for name,x in [('DigitalThermometer',-.20),('PowerMeter',.20)]:
            self._mesh(name+'/Case',place(geo.rounded_box((.25,.065,.15),.008,corner_segments=8),x,.25,.315),blue)
            self._mesh(name+"/Upright",place(geo.rounded_box((.026,.026,.186),.003),x,.25,.147),self.m["steel"])
            self._mesh(name+"/Support",place(geo.rounded_box((.18,.094,.014),.003),x,.25,.047),blue)
        self.digital = InstrumentFace(self,'DigitalThermometer',(-.20,.213,.315),.24,'PROBE / TIMER',('NO SAMPLE',),emissive=True)
        self.power_face = InstrumentFace(self,'PowerMeter',(.20,.213,.315),.24,'HEATER / BALANCE',('NO SAMPLE',),emissive=True)
        self.bath_face = InstrumentFace(self,'ReferenceBath',(-.44,-.02,.12),.16,'REFERENCE BATH',('40.00 degC',),emissive=True)
        self.service = InstrumentFace(self,'Service',(.35,.02,.14),.18,'SERVICE',('AS RECEIVED',))
        self._mesh('Service/Case',place(geo.rounded_box((.20,.045,.11),.004),.35,.047,.14),blue)
        self._mesh('Service/Stand',place(geo.rounded_box((.08,.06,.045),.003),.35,.047,.0625),self.m['steel'])
        self.set_records({})
        return self

    def set_records(self,state):
        bath = state.get('mode') == 'bath'
        self.probe_move.Set(Gf.Vec3d(-.55,.04,.02) if bath else Gf.Vec3d(0,0,0))
        self.heater_move.Set(Gf.Vec3d(0,0,.12) if bath else Gf.Vec3d(0,0,0))
        # Water density is 1 g/mL in the task's lumped model. Integrate the tapered inner cup.
        r0=(CUP_BOTTOM_RADIUS-.004)*.80
        slope=(CUP_TOP_RADIUS-CUP_BOTTOM_RADIUS)*.80/CUP_HEIGHT
        lo,hi=0.,CUP_HEIGHT-.004
        # Mesh is authored before the task-local radial transform (volume scales as s²).
        volume=state.get('mass_g',75.)*1e-6/CUP_RADIAL_SCALE**2
        for _ in range(48):
            h=(lo+hi)/2
            if math.pi*(r0*r0*h+r0*slope*h*h+slope*slope*h**3/3)<volume:
                lo=h
            else:
                hi=h
        h=(lo+hi)/2
        update_mesh(self.mixed_liquid,place(geo.lathe([(0,0),(r0,0),(r0+slope*h,h),(0,h)],segments=64),.12,.02,BENCH_TOP+.012))
        UsdGeom.Imageable(self.mixed_liquid).MakeVisible()
        rows = {r['instrument']:r for r in state.get('instrument_records',[])}
        if rows:
            self.digital.set([f"{rows['temperature']['value']:.2f} degC",f"t = {rows['time']['value']:.0f} s"])
            self.power_face.set([f"P = {rows['power']['value']:.2f} W",f"m = {rows['mass']['value']:.1f} g"])
        else:
            self.digital.set(['NO SAMPLE'])
            self.power_face.set(['NO SAMPLE'])
        self.service.set([state.get('phase','diagnosis').upper(),', '.join(state.get('repairs',[])) or 'AS RECEIVED'])

    def camera_view(self,view):
        face = {'thermometer':self.digital,'power_meter':self.power_face,'reference_bath':self.bath_face}.get(view)
        if face:
            return face.camera()
        if view == 'calorimeter':
            return ([.28,-.28,1.03], [.12,.02,.56])
        return ([.20,-1.28,1.14], [-.06,-.02,.63])
