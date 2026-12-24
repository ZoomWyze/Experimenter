"""Rebuildable double-slit optical bench with a physical beam, slit plate and screen."""
from __future__ import annotations
from phybench.labkit.asset_finish import author_apparatus_mesh
import math, os
from pathlib import Path
from typing import Any
import numpy as np
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place, update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from .instrument_panel import sample_panel,control_panel

BENCH_ORIGIN=(0.0,0.0,0.47)
DISPLAY_CENTERS={"laser":(-.48,-.14,.32),"screen_scale":(.060,-.40,.225),"pattern":(.40,-.40,.225)}
class DoubleSlitGeometryIdentificationBench:
    def __init__(self,stage,root_path: str,*,texture_dir=None,texture_resolver=None,quality="realtime"):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage,self.root_path=stage,root_path; self.bench_path=root_path+"/Bench"
        UsdGeom.Xform.Define(stage,self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self._display_state = {}
        self.materials=MaterialLibrary(stage,root_path+"/Looks",str,quality=quality)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get("PHYBENCH_STUDIO_CAPTURE_ROOT","/tmp"))/"instrument-textures"/"double_slit_geometry_identification"
        self.instrument_texture_resolver=texture_resolver or str
    def _mesh(self,name,data,material): return author_apparatus_mesh(self, name, data, material)
    def box(self,name,center,size,mat): return self._mesh(name,place(geo.rounded_box(size,min(size)/8),*center),mat)
    def build(self):
        m=self.materials; table=m.preview("Table",(.035,.045,.055),roughness=.32); steel=m.preview("Steel",(.52,.57,.62),metallic=.8,roughness=.25)
        blue=m.preview("Instrument",(.03,.15,.30),roughness=.35); black=m.preview("OpticalBlack",(.008,.010,.012),roughness=.25); white=m.preview("Screen",(.88,.88,.82),roughness=.7)
        red=m.preview("LaserGlow",(.65,.02,.01),emissive=(3.0,.01,.005)); gold=m.preview("Markings",(.95,.70,.12),metallic=.2)
        self.laser_material=red
        self.box("Table",(.265,0,.025),(2.18,.94,.05),table)
        self.box("Rail",(.275,.02,.09),(2.,.08,.035),steel)
        self.box("Laser/Body",(-.62,0,.30),(.24,.22,.22),blue); self.box("Laser/Collar",(-.47,0,.30),(.045,.12,.12),steel)
        self.box("Laser/DisplayHousing",(-.48,-.105,.32),(.23,.05,.18),blue)
        for i,x in enumerate((-.62,-.12,.61,1.19)):
            self.box(f"RailShoe{i}",(x,.02,.06125),(.115,.135,.0225),black)
        self.box("Laser/Pedestal",(-.62,.02,.14875),(.13,.08,.0825),steel)
        self.box("Laser/Flange",(-.496,0,.30),(.008,.14,.14),black)
        # The two side rails retain a sealed, replaceable mask cartridge.
        self.box("SlitMount",(-.095,0,.115),(.045,.32,.015),steel)
        self.box("Carrier/Header",(-.095,0,.4875),(.045,.32,.015),steel)
        for j,y in enumerate((-.155,.155)):
            self.box(f"Carrier/Side{j}",(-.095,y,.30125),(.045,.01,.3575),steel)
        # A sealed mask cartridge. No dimensions or magnified proxies of the
        # unknown slit pair are encoded in the externally visible hardware.
        self.box("SlitPlate/Cartridge",(-.095,0,.30125),(.012,.30,.3575),black)
        for j,side in enumerate((-1,1)):
            ring = geo.lathe([(.020,0),(.053,0),(.053,.006),(.049,.010),(.020,.010)],
                             closed_profile=True,segments=64)
            self._mesh(f"SlitPlate/Retainer{j}",place(ring,-.095+side*.006,0,.30,
                       rotations=(("y",90*side),)),steel)
            for k in range(4):
                angle = math.pi/2*k + math.pi/4
                screw=geo.lathe([(0,0),(.006,0),(.006,.002),(0,.002)],segments=6)
                self._mesh(f"SlitPlate/Bolt{j}_{k}",place(screw,-.095+side*.016,
                           .039*math.cos(angle),.30+.039*math.sin(angle),
                           rotations=(("y",90*side),)),black)
        from phybench.labkit.precision_hardware import collar
        for i,x in enumerate((-.4475,-.425)):
            self._mesh(f"Laser/Filter{i}",place(collar(.010,.041,.022),x,0,.30,
                       rotations=(("y",90),)),black if i==0 else steel)
        self._mesh("Laser/Beam",geo.tube([(-.4475,0,.30),(-.101,0,.30)],.002),red)
        self.beam = self._mesh("Laser/Path",geo.tube([(-.089,0,.30),(.905,0,.30)],.0015),red)
        # All components of the carriage share one transform. The unshifted
        # sensitive face is x=.603 m and the mask plane is x=-.095 m.
        self.carriage = UsdGeom.Xform.Define(self.stage,self.bench_path+"/Screen").AddTranslateOp()
        for side,y in enumerate((-.025,.065)):
            self.box(f"Screen/Bearing{side}",(.624,y,.092),(.116,.010,.031),black)
        marks = []
        for j in range(41):
            h=.019 if j%10==0 else (.013 if j%5==0 else .008)
            marks.append(place(geo.rounded_box((.0015,.001,h),.0003),.805+j*.01,-.0215,.104-h/2))
        self._mesh("Scale/Divisions",geo.merge(*marks),black)
        self.box("Screen/Index",(.603,-.031,.107),(.003,.002,.014),gold)
        self.box("Screen/Panel",(.624,0,.43),(.042,.82,.62),white)
        self.box("Screen/Frame",(.624,0,.11375),(.05,.88,.0125),steel)
        self.box("Screen/Header",(.624,0,.755),(.05,.88,.03),steel)
        for j,y in enumerate((-.425,.425)):
            self.box(f"Screen/Side{j}",(.624,y,.43),(.05,.03,.62),steel)
            self.box(f"Screen/Foot{j}",(.624,y,.07875),(.13,.045,.0575),black)
        for i in range(17):
            y=-.40+i*.05; self.box(f"Screen/Scale{i}",(.65,y,.12),(.012,.003,.025 if i%5==0 else .014),gold)
        self.faces={}
        for view,title in (("laser","LASER"),("screen_scale","SCREEN SCALE"),("pattern","PHOTODIODE PATTERN")):
            width=.22 if view=="laser" else (.28 if view=="screen_scale" else .30)
            self.faces[view]=InstrumentFace(self,view,DISPLAY_CENTERS[view],width,title,("NO SAMPLE",), emissive=True)
        self.box("Screen/ReadoutHousing",(.060,-.35,.225),(.32,.06,.21),blue)
        self.box("Photodiode/ReadoutHousing",(.40,-.35,.225),(.34,.06,.21),blue)
        for j,(x,y) in enumerate(((.060,-.35),(.40,-.35))):
            self.box(f"Monitor{j}/Shoe",(x,y,.059),(.165,.116,.018),black)
            self.box(f"Monitor{j}/Mast",(x,y,.094),(.036,.036,.052),steel)
        from phybench.labkit.laboratory import instrument_base, signal_lead
        instrument_base(self, 2.18,.94,.05,center_x=.265)
        # The moving lead returns in a constant-length U behind the readout.
        self.lead = self._mesh("Harness/Photodiode",self._lead_path(.905),black)
        signal_lead(self,"Position",[
            (.060,-.32,.225),(.060,-.26,.225),(.060,-.21,.053),
            (.060,-.05,.053),(.060,-.045,.09),(.060,-.02,.09)])
        blank_curve=[(.65,-.38+i*.76/80,.18) for i in range(81)]
        self.pattern_curve=self._mesh("Screen/PatternCurve",geo.tube(blank_curve,.005,segments=8),red)
        self._mesh("Screen/Centerline",geo.tube([(.648,0,.12),(.648,0,.76)],.003,segments=8),gold)
        UsdLux.DomeLight.Define(self.stage,self.root_path+"/Sky").CreateIntensityAttr(700)
        light=UsdLux.RectLight.Define(self.stage,self.root_path+"/Softbox"); light.CreateIntensityAttr(1900); light.CreateWidthAttr(1.5); light.CreateHeightAttr(1.0); UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0,-.55,1.65))
        self.set_state({}); return self
    @staticmethod
    def _lead_path(face):
        from phybench.labkit.electrical import rounded_route
        # Compensate carriage travel with a translating return bend.
        tip = .5 * (face + 1.40)
        return geo.tube(rounded_route([
            (.40,-.32,.225),(.40,-.27,.225),(.40,-.27,.054),
            (tip,-.27,.054),(tip,-.17,.054),(face-.052,-.17,.054),
            (face-.052,-.17,.114),(face,-.17,.114)],.034),.003,segments=12)

    def set_state(self,state:dict[str,Any]):
        self._display_state = state
        self._raw_records=[]
        for event in (state.get("patterns") or [])[-1:]:
            candidate=[r for r in state.get("displayed",[]) if r.get("reading_id") in event["reading_ids"]]
            if len(candidate)==164:
                self._raw_records=candidate;break
        self._raw_event_id=self._raw_records[0]["event_id"] if self._raw_records else ""
        displayed=state.get("displayed") or []; latest={r.get("instrument"):r for r in displayed}
        wavelength=state.get("wavelength_nm",latest.get("wavelength_nm",{}).get("value",500)); distance=state.get("distance_m",latest.get("screen_distance_m",{}).get("value",1.0))
        face = float(state.get("distance_m",1.0)) - .095
        self.carriage.Set(Gf.Vec3d(face-.603,0,0))
        update_mesh(self.beam,geo.tube([(-.089,0,.30),(face,0,.30)],.0015))
        update_mesh(self.lead,self._lead_path(face))
        laser_colors={500:((.04,.80,.26),(0.08,2.4,.38)),600:((1.0,.32,.01),(3.0,.40,.01)),650:((.90,.02,.008),(3.0,.02,.008))}
        diffuse,emissive=laser_colors.get(int(wavelength),laser_colors[650])
        self.materials.set_preview_color("LaserGlow",diffuse,emissive=emissive)
        record=next((r for r in self._raw_records if r["instrument"]=="wavelength_nm"),None)
        self.faces["laser"].set_image(control_panel("LASER WAVELENGTH",record,".0f","nm",wavelength))
        record=next((r for r in self._raw_records if r["instrument"]=="screen_distance_m"),None)
        self.faces["screen_scale"].set_image(control_panel("SCREEN DISTANCE",record,".2f","m",distance))
        intensities=[r for r in self._raw_records if r.get("instrument")=="intensity"]
        self.pattern_curve.CreateVisibilityAttr().Set(
            UsdGeom.Tokens.inherited if intensities else UsdGeom.Tokens.invisible)
        if intensities:
            values=[float(r.get("value",0)) for r in intensities[-81:]]; pos=[float(r.get("position_mm",0)) for r in intensities[-81:]]
            newest=next(e for e in state["patterns"] if e["event_id"]==self._raw_event_id)
            wavelength=newest.get("wavelength_nm",wavelength); distance=newest.get("distance_m",distance)
            self.faces["pattern"].set_plot(pos,values,x_label="y (mm)",y_label="relative intensity",caption=f"lambda {float(wavelength):.0f} nm  L {float(distance):.2f} m",x_range=(-8.0,8.0),y_range=(0.0,1.0))
            points=[(.65,-.38+(p+8)/16*.76,.18+.48*float(v)) for p,v in zip(pos,values)]
            if len(points) == 1: points = points + [(points[0][0], points[0][1] + .01, points[0][2])]
            update_mesh(self.pattern_curve,geo.tube(points,.005,segments=8))
        else:
            self.faces["pattern"].set_plot([],[],x_label="y (mm)",y_label="relative intensity",caption="no detector sample",x_range=(-8.0,8.0),y_range=(0.0,1.0))
    def camera_view(self,view):
        self.set_state(self._display_state)
        if view.startswith("pattern_values_"):
            page=int(view.rsplit("_",1)[1])-1
            self.faces["pattern"].set_image(sample_panel(self._raw_records,self._raw_event_id,page))
            return self.faces["pattern"].camera(origin=(0,0,.47))
        if view=="overview": return ([1.55,-1.70,1.48],[0,.02,.82])
        if view=="laser": return self.faces[view].camera(origin=(0,0,.47))
        if view=="slit_plate": return ([.55,-.252,.885],[-.095,.0,.77])
        if view=="screen_scale": return self.faces[view].camera(origin=(0,0,.47))
        if view=="pattern": return self.faces[view].camera(origin=(0,0,.47))
        if view=="instruments": return ([.15,-1.42,1.05],[.05,.10,.68])
        raise ValueError(f"unknown double-slit camera view: {view}")
__all__=["BENCH_ORIGIN","DoubleSlitGeometryIdentificationBench"]
