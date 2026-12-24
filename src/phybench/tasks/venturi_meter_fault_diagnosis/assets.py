"""Rebuildable Venturi apparatus with independent pressure taps."""
from phybench.labkit.fluid_bench import FluidBench
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place, update_mesh
from math import pi, sin, cos
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
from pxr import UsdLux, UsdGeom, Gf

TEXTURE_VERSION = 1


class VenturiMeterFaultDiagnosisBench(FluidBench):
    def build(self):
        m = self.materials
        self.steel = m.preview('Steel',(.6,.65,.68),metallic=.8,roughness=.3)
        self.blue = m.preview('Blue',(.04,.23,.32),roughness=.4)
        self.dark = m.preview('Rubber',(.04,.045,.05),roughness=.6)
        glass = m.glass('Borosilicate')
        self.box('Table',(0,.12,.02),(1.2,.56,.04),self.dark)
        from phybench.labkit.laboratory import instrument_base
        instrument_base(self, 1.2,.56,.04, center_y=.12)
        self.box("Supply/Pump",(-.53,.12,.101),(.108,.155,.122),self.blue)
        self.cylinder("Supply/Regulator",(-.53,.12,.175),.029,.026,self.steel)
        # Horizontal tube: actual inlet ID 12.7 mm and throat ID 4.07 mm.
        profile = [(.009,-.23),(.009,-.10),(.004,.0),(.009,.14),(.009,.23),
                   (.00635,.23),(.00635,.14),(.002035,0),(.00635,-.10),(.00635,-.23)]
        self._mesh('Venturi/TransparentBody',place(geo.lathe(profile,segments=64),0,0,.22,rotations=(('y',90),)),glass)
        for i,x in enumerate((-.20,.20)):
            self.box(f'Support{i}/Base',(x,0,.06),(.10,.16,.04),self.blue)
            self.box(f'Support{i}/Stand',(x,0,.14),(.025,.04,.14),self.steel)
            ring=geo.lathe([(.009,-.011),(.014,-.011),(.014,.011),(.009,.011)],closed_profile=True)
            self._mesh(f"Support{i}/Saddle",place(ring,x,0,.22,rotations=(("y",90),)),self.blue)
        from phybench.labkit.electrical import rounded_route
        for name,x,y in [('WorkingUpstream',-.12,-.02),('WorkingThroat',0,-.02),('ReferenceUpstream',-.12,.02),('ReferenceThroat',0,.02)]:
            port = (-.36 if y < 0 else 0) + (-.06 if x < 0 else .06)
            z = (.31 if y < 0 else .365) + (.02 if x < 0 else 0)
            r = .009 if x < 0 else .004
            # Route along the top of each pressure pickup, then behind the
            # flow tube. The face of the valve and both gauges stay clear.
            path = [(x,y*r/.02,.22),(x,y,.22),(x,y,.245),
                    (x,.065+(.03 if y>0 else 0),z-.045),
                    (port,.16,z),(port,.275,.385)]
            self.cylinder("PressureTaps/Fitting"+name,(port,.275,.382),.006,.012,self.steel)
            self._mesh("PressureTaps/"+name,geo.tube(rounded_route(path,.023),.002,segments=12),
                       self.dark if y < 0 else self.blue)
        self._mesh('Supply/Tube',geo.tube([(-.5,.12,.10),(-.32,.12,.10),(-.32,0,.22),(-.23,0,.22)],.008,segments=16),self.steel)
        self.box('Valve/Body',(-.32,.12,.10),(.065,.065,.05),self.blue)
        self.box("Valve/Foot",(-.32,.12,.0575),(.065,.065,.035),self.dark)
        self.cylinder("Valve/Stem",(-.32,.12,.135),.006,.025,self.steel)
        self.cylinder("Collection/Pad",(.42,.10,.045),.069,.01,self.dark)
        # The lever is a fixed isolation fitting, not the flow controller.
        self.box('Valve/Handle',(-.32,.12,.15),(.09,.015,.012),self.dark)
        self.cylinder("Valve/Cap",(-.32,.12,.157),.007,.003,self.steel)
        regulator = UsdGeom.Xform.Define(self.stage,self.bench_path+"/Regulation")
        regulator.AddTranslateOp().Set(Gf.Vec3d(-.53,.12,.188))
        self.dial = regulator.AddRotateZOp()
        from phybench.labkit.precision_hardware import fluted_drum
        self._mesh("Regulation/Knob",fluted_drum(.026,.018),self.dark)
        self.box("Regulation/Pointer",(0,.018,.0185),(.003,.014,.001),self.steel)
        for j,x in enumerate((-.23,.23)):
            nut=geo.lathe([(.008,-.012),(.016,-.012),(.016,.012),(.008,.012)],
                          segments=6,closed_profile=True)
            self._mesh(f"Venturi/Union{j}",place(nut,x,0,.22,rotations=(("y",90),)),self.steel)
        # A 2 L cylinder receives the largest allowed 60 s collection.
        self._mesh('Collection/Wall',place(geo.lathe([(.063,0),(.063,.20),(.06,.20),(.06,0)],segments=64),.42,.10,.06),glass)
        self.cylinder('Collection/Base',(.42,.10,.055),.07,.01,self.steel)
        self._mesh('Outlet/Tube',geo.tube(rounded_route([(.23,0,.22),(.31,0,.22),(.31,0,.31),(.42,.10,.31),(.42,.10,.27)],.032),.008,segments=16),self.steel)
        water = m.preview("CollectedLiquid",(.055,.417,.59),opacity=.65,roughness=.22)
        self.fill = self._mesh("Collection/Liquid",self._liquid(1.),water)
        # The cylinder is graduated in 100 mL intervals. Mark only the front arc.
        marks = []
        for i in range(1,21):
            z = .06 + self._height(100*i)
            length = .36 if i%5 == 0 else .19
            marks.append(geo.tube([(.42+.0635*sin(a),.10-.0635*cos(a),z)
                                   for a in [length*j/8 for j in range(9)]],.0006,segments=8))
        self._mesh("Collection/Graduations",geo.merge(*marks),self.dark)
        self.faces = {}
        for key,x,title in [('working_gauge',-.36,'WORKING DIFFERENTIAL'),('reference_gauge',0.,'REFERENCE DIFFERENTIAL'),('collection_cylinder',.36,'COLLECTION / TIMER')]:
            self.box(key+"/Pedestal",(x,.30,.050),(.16,.105,.020),self.blue)
            self.box(key+"/Upright",(x,.30,.2225),(.032,.035,.325),self.steel)
            self.box(key+'/Case',(x,.30,.48),(.31,.08,.19),self.blue)
            self.faces[key] = InstrumentFace(self,key,(x,.255,.48),.29,title,('NO SAMPLE',), emissive=True)
        UsdLux.DomeLight.Define(self.stage,self.root_path+'/Sky').CreateIntensityAttr(700)
        light = UsdLux.RectLight.Define(self.stage,self.root_path+'/Softbox')
        light.CreateIntensityAttr(1300)
        light.CreateWidthAttr(1.2)
        light.CreateHeightAttr(.8)
        UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0,-.2,1.7))
        self.set_state({})
        return self

    @staticmethod
    def _height(ml):
        return ml * 1e-6 / (pi * .06**2)

    @classmethod
    def _liquid(cls,ml):
        top = cls._height(ml)
        return place(geo.lathe([(0,0),(.0597,0),(.0597,top+.0006),(.058,top),
                                (0,top)],segments=64),.42,.10,.0601)

    def set_state(self,state):
        rows = {r['instrument']:r for r in state.get('instrument_records',[])}
        # Only the public pump setting and the same displayed collection record
        # as the LCD can move the hardware. Never derive volume from true flow.
        self.dial.Set(135.-135.*float(state.get("flow_l_min",0.)))
        volume = float(rows.get("volume_ml",{}).get("value",0.))
        if volume > 0:
            update_mesh(self.fill,self._liquid(min(2200.,volume)))
        self.fill.CreateVisibilityAttr().Set(
            UsdGeom.Tokens.inherited if volume>0 else UsdGeom.Tokens.invisible)
        def shown(name,unit,decimals):
            return f"{rows[name]['value']:.{decimals}f} {unit}" if name in rows else 'NO SAMPLE'
        self.faces['working_gauge'].set((shown('working_pa','Pa',0),shown('elapsed_s','s',1)))
        self.faces['reference_gauge'].set((shown('reference_pa','Pa',0),))
        self.faces['collection_cylinder'].set((shown('volume_ml','mL',0),shown('collection_s','s',1)))

    def camera_view(self,view):
        if view=='timer':
            face = self.faces['collection_cylinder']
            x, y, z = face.center
            target = [x + .02, y, z + .47]
            return ([x + .02, y - .36, z + .47], target)
        if view=='valve':
            return ([-.325,.155,.89],[-.32,.12,.62])
        return super().camera_view(view)
