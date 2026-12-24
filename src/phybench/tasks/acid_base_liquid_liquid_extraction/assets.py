"""Task-owned separatory funnel, phase volumes and event-linked instrument faces."""
from phybench.labkit.asset_finish import author_apparatus_mesh
from pathlib import Path
import math
import os
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place, update_mesh
from phybench.labkit.instrument_face import InstrumentFace

BENCH_ORIGIN = (0., 0., .47)
# Inner radius (m), height above task bench (m). Volume is integrated in m^3.
PROFILE = ((.004,.23),(.006,.25),(.022,.28),(.028,.32),(.025,.35),(.009,.38),(.009,.41))


def radius(z):
    for (r0,z0),(r1,z1) in zip(PROFILE,PROFILE[1:]):
        if z <= z1:
            return r0+(r1-r0)*(z-z0)/(z1-z0)
    return PROFILE[-1][0]


def volume_to(z):
    volume = 0.
    for (r0,z0),(r1,z1) in zip(PROFILE,PROFILE[1:]):
        top = min(z,z1)
        if top > z0:
            rt = radius(top)
            volume += math.pi*(top-z0)*(r0*r0+r0*rt+rt*rt)/3
        if z <= z1:
            break
    return volume*1e6


def level(volume_ml):
    lo,hi = PROFILE[0][1],PROFILE[-1][1]
    for _ in range(45):
        mid = (lo+hi)/2
        if volume_to(mid) < volume_ml:
            lo = mid
        else:
            hi = mid
    return (lo+hi)/2


def liquid_mesh(lower_ml, upper_ml):
    low, high = level(lower_ml), level(max(lower_ml+.001,upper_ml))
    profile = [(0,low),(radius(low),low)]
    profile += [(r,z) for r,z in PROFILE if low < z < high]
    profile += [(radius(high),high),(0,high)]
    return place(geo.lathe(profile,segments=64), 0,-.08,0)


class AcidBaseLiquidLiquidExtractionBench:
    def __init__(self, stage, root_path, *, texture_dir=None, texture_resolver=None, quality="realtime"):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage,self.root_path = stage,root_path
        self.bench_path = root_path+"/Bench"
        UsdGeom.Xform.Define(stage,self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.materials = MaterialLibrary(stage,root_path+"/Looks",lambda n:n,quality=quality)
        self.instrument_texture_dir = texture_dir or (Path(os.environ.get("PHYBENCH_STUDIO_CAPTURE_ROOT","/workspace/phybench/runs/studio")).parent/"instrument-textures"/"acid_base_liquid_liquid_extraction")
        self.instrument_texture_resolver = texture_resolver or str

    def _mesh(self,name,data,material):
        return author_apparatus_mesh(self, name, data, material)

    def box(self,name,center,size,material):
        return self._mesh(name,place(geo.rounded_box(size,min(.003,min(size)/4)),*center),material)

    def cylinder(self,name,x,y,z,r,h,material):
        return self._mesh(name,place(geo.lathe([(0,0),(r,0),(r,h),(0,h)]),x,y,z),material)

    def build(self):
        m=self.materials
        dark=m.preview("Table",(.055,.07,.085),roughness=.7)
        metal=m.preview("Metal",(.45,.5,.55),metallic=.7,roughness=.3)
        white=m.preview("Ceramic",(.7,.74,.75),roughness=.45)
        glass=m.preview("Glass",(.65,.8,.85),opacity=.16,roughness=.12)
        water=m.preview("Aqueous",(.08,.38,.65),roughness=.3)
        organic=m.preview("Organic",(.85,.57,.15),roughness=.3)
        self.box("Table",(0,0,.025),(1.6,.82,.05),dark)
        from phybench.labkit.laboratory import instrument_base
        instrument_base(self, 1.6,.82,.05)
        self.box("Stand/Base",(.09,.02,.065),(.22,.20,.03),metal)
        self.cylinder("Stand/Rod",.10,.06,.08,.008,.40,metal)
        self._mesh("Stand/Clamp",geo.tube(
            [(.10,.06,.38),(.10,-.08,.38),(.016,-.08,.38)],.006,segments=16),metal)
        self._mesh("Stand/NeckRing",place(geo.lathe(
            [(.0115,0),(.016,0),(.016,.008),(.0115,.008),(.0115,0)],segments=48),
            0,-.08,.376),metal)
        outer_profile = [(r+.0015,z) for r,z in PROFILE]
        self._mesh("Funnel/Glass",place(geo.lathe(geo.glass_wall_profile(outer_profile,.0015)),0,-.08,0),glass)
        self.cylinder("Funnel/Stopper",0,-.08,.41,.012,.014,white)
        self.cylinder("Funnel/Stem",0,-.08,.16,.004,.07,glass)
        self.box("Funnel/Stopcock",(0,-.08,.218),(.045,.012,.012),white)
        self.water_mesh=self._mesh("Funnel/Aqueous",liquid_mesh(0,20),water)
        self.organic_mesh=self._mesh("Funnel/Organic",liquid_mesh(20,21),organic)
        # Sample containers under the collection side, with physically scaled fill volumes.
        self.bottle_liquids={}
        for name,x,mat in (("Product",-.28,organic),("Waste",.28,water)):
            shell=geo.glass_wall_profile(((.024,0),(.024,.09),(.012,.105)),.0015)
            self._mesh(name+"/Bottle",place(geo.lathe(shell),x,-.16,.05),glass)
            liquid=UsdGeom.Cylinder.Define(self.stage,self.bench_path+"/"+name+"/Liquid")
            liquid.CreateRadiusAttr(.022);liquid.CreateHeightAttr(.001)
            from pxr import UsdShade
            UsdShade.MaterialBindingAPI.Apply(liquid.GetPrim()).Bind(mat)
            transform=liquid.AddTranslateOp();transform.Set(Gf.Vec3d(x,-.16,.051))
            self.bottle_liquids[name]=(liquid,transform,x)
        for j,x in enumerate((-.28,.28)):
            self.box(f"Card{j}/Clip",(x,-.183,.10),(.108,.0035,.055),metal)
            self.box(f"Card{j}/Seat",(x,-.183,.062),(.083,.018,.024),dark)
        self.product_label=InstrumentFace(self,"ProductLabel",(-.28,-.185,.10),.10,"PRODUCT",("0.0 mL",))
        self.waste_label=InstrumentFace(self,"WasteLabel",(.28,-.185,.10),.10,"WASTE",("0.0 mL",))
        self.ph_face=InstrumentFace(self,"PHMeter",(-.48,.20,.46),.30,"AQUEOUS pH",("4.80",),emissive=True)
        self.ledger_face=InstrumentFace(self,"Ledger",(-.48,.20,.25),.34,"SOLVENT mL",("USED 0.0 / 30.0","PRODUCT 0.0 WASTE 0.0"),emissive=True)
        self.assay_face=InstrumentFace(self,"Assay",(.46,.20,.49),.42,"PHASE MASS mg",("NO ASSAY","A --","B --"),emissive=True)
        self.info_face=InstrumentFace(self,"Sample",(.46,.20,.23),.36,"ASSAY CONDITIONS",("V -- mL","pH --"),emissive=True)
        for name,x,z,width in (("PHMeter",-.48,.46,.30),("Ledger",-.48,.25,.34),
                               ("Assay",.46,.49,.42),("Sample",.46,.23,.36)):
            self.box(name+"/Case",(x,.211,z),(width+.012,.020,width/2+.012),dark)
        for name,x in (("Left",-.48),("Right",.46)):
            self.box(name+"/PanelSupport",(x,.23,.28),(.025,.025,.46),metal)
            self.box(name+"/PanelBase",(x,.23,.065),(.26,.13,.03),metal)
        UsdLux.DomeLight.Define(self.stage,self.root_path+"/Sky").CreateIntensityAttr(700)
        light=UsdLux.RectLight.Define(self.stage,self.root_path+"/Softbox")
        light.CreateIntensityAttr(1700);light.CreateWidthAttr(1.4);light.CreateHeightAttr(.8)
        UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0,-.6,1.6))
        self.set_state({})
        return self

    def set_state(self,state):
        self.ph_face.set((f"{state.get('ph',4.8):.2f}",))
        self.product_label.set((f"{state.get('product_volume_ml',0):.1f} mL",))
        self.waste_label.set((f"{state.get('waste_volume_ml',0):.1f} mL",))
        active=float(state.get("organic_volume_ml",0))
        update_mesh(self.water_mesh,liquid_mesh(0,20))
        update_mesh(self.organic_mesh,liquid_mesh(20,20+active))
        UsdGeom.Imageable(self.organic_mesh).MakeVisible() if active else UsdGeom.Imageable(self.organic_mesh).MakeInvisible()
        for name,key in (("Product","product_volume_ml"),("Waste","waste_volume_ml")):
            ml=float(state.get(key,0));cylinder,transform,x=self.bottle_liquids[name]
            h=max(.0001,ml*1e-6/(math.pi*.022**2))
            cylinder.GetHeightAttr().Set(h);transform.Set(Gf.Vec3d(x,-.16,.052+h/2))
            UsdGeom.Imageable(cylinder).MakeVisible() if ml else UsdGeom.Imageable(cylinder).MakeInvisible()
        self.ledger_face.set((f"USED {state.get('solvent_used_ml',0):.1f} / 30.0",
            f"PRODUCT {state.get('product_volume_ml',0):.1f} WASTE {state.get('waste_volume_ml',0):.1f}"))
        row=(state.get("readings") or [None])[-1]
        if row:
            self.assay_face.set((f"C{row['contact_id']} {row['phase'].upper()}",
                f"A {row['a_mg']:.3f}",f"B {row['b_mg']:.3f}"))
            self.info_face.set((f"V {row['volume_ml']:.1f} mL",f"pH {row['ph']:.2f}"))
        else:
            self.assay_face.set(("NO ASSAY","A --","B --"));self.info_face.set(("V -- mL","pH --"))

    def camera_view(self,view):
        views={
            "overview":([0,-1.65,1.45],[0,0,.78]),
            "ph_meter":([-.48,-.35,1.02],[-.48,.20,.93]),
            "assay":([.46,-.72,.96],[.46,.20,.842]),
            "separatory_funnel":([0,-.62,.83],[0,-.08,.76]),
            "fraction_rack":([0,-.86,.96],[0,-.12,.57]),
        }
        if view not in views: raise ValueError("unknown camera view")
        return views[view]
