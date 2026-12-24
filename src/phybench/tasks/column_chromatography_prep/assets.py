"""Rebuildable column, TLC station, fraction rack and product apparatus."""
from phybench.labkit.asset_finish import author_apparatus_mesh
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.labkit.textures import font

BENCH_ORIGIN = (0., 0., .47)
TEXTURE_VERSION = 3

class ColumnChromatographyPrepBench:
    def __init__(self, stage, root_path, *, texture_dir=None, texture_resolver=None, quality="realtime"):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage, self.root_path = stage, root_path
        self.bench_path = root_path + "/Bench"
        UsdGeom.Xform.Define(stage,self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self.materials = MaterialLibrary(stage,root_path+"/Looks",str,quality=quality)
        if texture_dir is not None:
            self.instrument_texture_dir = Path(texture_dir)
            self.instrument_texture_resolver = texture_resolver or str
    def _mesh(self,name,data,material):
        return author_apparatus_mesh(self, name, data, material)
    def box(self,name,center,size,mat):
        return self._mesh(name,place(geo.rounded_box(size,min(size)/8),*center),mat)
    def vessel(self,name,x,y,height,radius,mat,*,base=.024):
        profile = [(0,0),(radius,0),(radius,height),(radius-.001,height),(radius-.001,.002),(0,.002)]
        return self._mesh(name,place(geo.lathe(profile),x,y,base),mat)
    def tlc_scale(self):
        directory=Path(getattr(self,'instrument_texture_dir',Path(tempfile.gettempdir())/'phybench_column_textures_v3'))
        directory.mkdir(parents=True,exist_ok=True)
        path=directory/f'tlc-scale-v{TEXTURE_VERSION}.png'
        if not path.exists():
            image=Image.new('RGB',(1024,1024),(235,232,216));draw=ImageDraw.Draw(image)
            draw.text((20,14),'TLC / mm',font=font(36,bold=True),fill=(20,35,40))
            for mm in range(81):
                y=round(1024*(.9-mm/100))
                draw.line((135,y,215 if mm%10==0 else 185 if mm%5==0 else 163,y),fill=(20,35,40),width=3 if mm%10==0 else 2)
                if mm%10==0:draw.text((35,y-21),str(mm),font=font(38),fill=(20,35,40))
            for mm in (0,80):
                y=round(1024*(.9-mm/100));draw.line((240,y,930,y),fill=(20,35,40),width=3)
            draw.text((342,964),'A',font=font(34,bold=True),fill=(20,35,40))
            draw.text((650,964),'B',font=font(34,bold=True),fill=(20,35,40))
            image.save(path)
        resolver=getattr(self,'instrument_texture_resolver',str)
        mat=self.materials.preview('TLCScale',(1,1,1),roughness=.8,texture=resolver(path))
        self._mesh('TLC/Scale',place(geo.quad(.10,.10),-.30,-.0145,.095,rotations=(('x',90),)),mat)
    def build(self):
        m=self.materials
        metal=m.preview("Steel",(.5,.55,.6),metallic=.8)
        dark=m.preview("Case",(.05,.12,.19))
        white=m.preview("Silica",(.88,.86,.76))
        glass=m.glass("Glass",thin_walled=True)
        self.box("Base",(0,0,.012),(.95,.58,.024),dark)
        from phybench.labkit.laboratory import instrument_base
        instrument_base(self, .95,.58,.024)
        self.box("Stand/Base",(-.10,.16,.039),(.18,.16,.03),metal)
        self.box("Stand/Rod",(-.10,.18,.32),(.014,.014,.57),metal)
        for z in (.19,.47):
            ring=geo.lathe([(.017,0),(.022,0),(.022,.014),(.017,.014)],closed_profile=True)
            key=f"Stand/Clamp{int(z*100)}"
            self._mesh(key,place(ring,0,.14,z-.007),metal)
            self.box(key+"Arm",(-.0605,.14,z),(.079,.012,.012),metal)
            self.box(key+"Boss",(-.10,.16,z),(.024,.06,.025),dark)
        self.vessel("Column/Tube",0,.14,.48,.017,glass,base=.147)
        self.vessel("Column/Packing",0,.14,.34,.014,white,base=.149)
        self.box("Column/Stopcock",(0,.14,.14),(.065,.014,.014),metal)
        self._mesh("Column/Tip",place(geo.lathe(
            [(.002,0),(.003,0),(.009,.023),(.009,.035),(.002,.035)],
            closed_profile=True),0,.14,.112),glass)
        from phybench.labkit.precision_hardware import collar, fluted_drum
        self._mesh("Column/Rim",place(collar(.015,.019,.005),0,.14,.625),glass)
        self._mesh("Column/TapGrip",place(fluted_drum(.012,.015),-.0325,.14,.14,
                   rotations=(("y",-90),)),dark)
        self.vessel("Column/Receiver",0,.14,.07,.015,glass)
        self.box("TLC/Seat",(-.30,-.01,.0345),(.126,.068,.021),metal)
        self.box("TLC/Plate",(-.30,-.011,.095),(.10,.0068,.10),white)
        self.tlc_scale()
        self.spot_ops=[]
        for i,x in enumerate((-.315,-.285)):
            group=UsdGeom.Xform.Define(self.stage,self.bench_path+f"/TLC/Spot{i}")
            self.spot_ops.append(group.AddTranslateOp())
            self.box(f"TLC/Spot{i}/Mark",(x,-.0148,.055),(.004,.0006,.0006),dark)
        self.box("Rack/Base",(.24,-.04,.0325),(.35,.17,.017),metal)
        for i,y in enumerate((-.111,-.059,-.007,.045)):
            self.box(f"Rack/Divider{i}",(.24,y,.054),(.342,.004,.026),dark)
        for i,x in enumerate((.0685,.1115,.1545,.1975,.2405,.2835,.3265,.3695,.4125)):
            for j,y in enumerate((-.085,-.033,.019)):
                self.box(f"Rack/Stop{i}_{j}",(x,y,.054),(.003,.048,.026),dark)
        self.vial_ops=[]
        liquid=m.liquid("Eluate",(.65,.72,.78))
        for i in range(24):
            x,y=.09+(i%8)*.043,-.085+(i//8)*.052
            self.vessel(f"Rack/Vial{i}",x,y,.07,.015,glass,base=.041)
            group=UsdGeom.Xform.Define(self.stage,self.bench_path+f"/Rack/Fill{i}")
            group.AddTranslateOp().Set(Gf.Vec3d(x,y,.043))
            self.vial_ops.append(group.AddScaleOp())
            profile=[(0,0),(.012,0),(.012,.05),(0,.05)]
            self._mesh(f"Rack/Fill{i}/Liquid",geo.lathe(profile),liquid)
        self.vessel("Product/Flask",.33,.18,.14,.045,glass)
        self.box("Detector/Case",(.15,.20,.099),(.23,.14,.15),dark)
        for label,x,y,z in (("Column",-.070,.052,.40),("Product",.412,.137,.23),
                            ("TLC",-.385,-.018,.20)):
            self.box(label+"/Post",(x,y,(z+.024)/2),(.013,.012,z-.024),metal)
            self.box(label+"/Foot",(x,y,.028),(.036,.07,.008),dark)
        self.faces={}
        for name,center,title in (("detector",(.15,.124,.12),"TWO CHANNEL DETECTOR"),
                                  ("column",(.01,.04,.40),"COLUMN VOLUME"),
                                  ("product",(.33,.125,.23),"PRODUCT MASS"),
                                  ("tlc_plate",(-.30,-.03,.20),"TLC CONDITION")):
            self.faces[name]=InstrumentFace(self,name,center,.19,title,("NO READING",), emissive=True)
        UsdLux.DomeLight.Define(self.stage,self.root_path+"/Sky").CreateIntensityAttr(700)
        self.set_state({})
        return self
    def set_state(self,state):
        rows=state.get("instrument_records",[])
        groups={"detector":("fraction_a_mg","fraction_b_mg","detector_a_fraction","detector_b_fraction"),
                "column":("column_volume_ml",),"product":("product_mass_mg",),"tlc_plate":("solvent_strength",)}
        for name,keys in groups.items():
            selected=[r for r in rows if r["instrument"] in keys][-2:]
            lines=[]
            for r in selected:
                identity = r.get("fraction_id", r.get("sample_id"))
                label = f"#{identity} " if identity is not None else ""
                lines.append(f"{label}{r['instrument']}: {r['value']:.3f} {r['unit']}")
            self.faces[name].set(tuple(lines) or ("NO READING",))
        plates=state.get("plates",[])
        plate=plates[-1] if plates else {"a":0,"b":0}
        for op,key in zip(self.spot_ops,("a","b")):
            op.Set(Gf.Vec3d(0,0,float(plate[key])*.001))
        fractions=state.get("fractions",[])
        for i,op in enumerate(self.vial_ops):
            filled=i<len(fractions) and fractions[i]["mass"]>0
            op.Set(Gf.Vec3f(1,1,1 if filled else .001))
    def camera_view(self,view):
        if view=="detector":
            return ([.15,-.22,.76],[.15,.124,.59])
        if view in ("product","column"):
            return self.faces[view].camera()
        if view=="tlc_plate":
            return ([-.30,-.22,.565],[-.30,-.0145,.565])
        if view=="fraction_rack":
            return ([.26,-.48,.90],[.24,-.02,.53])
        if view!="overview":
            raise ValueError("unknown chromatography camera view")
        return ([1.1,-1.3,1.4],[0,0,.68])

__all__=["BENCH_ORIGIN","ColumnChromatographyPrepBench"]
