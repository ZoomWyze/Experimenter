"""Task-local apparatus using shared fluid-bench geometry helpers; metres, Z up."""
from pathlib import Path
import os
from pxr import Gf,UsdGeom,UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
from phybench.labkit.fluid_bench import FluidBench as Base
TEXTURE_VERSION=1
class CoupledAssayDiagnosisBench(Base):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kw):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kw)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/'coupled_assay_diagnosis-v1'
        self.instrument_texture_resolver=texture_resolver or str
    def build(self):
        m=self.materials
        self.steel=m.preview('Steel',(.60,.65,.68),metallic=.75,roughness=.35)
        self.blue=m.preview('Housing',(.06,.20,.28),roughness=.55)
        self.white=m.preview('Ceramic',(.83,.86,.85),roughness=.6)
        self.dark=m.preview('Rubber',(.04,.05,.06),roughness=.7)
        self.glass=m.glass_window('FrostedGlass',depth=.001,roughness=.08)
        self.water=m.preview('Water',(.13,.45,.59),roughness=.35)
        self.box('Table',(0,0,.02),(1.5,.9,.04),self.dark)
        # Shared laboratory supplies the floor, underframe and storage.
        self.box('BackWall',(0,1.1,.4),(4.2,.05,2.53),self.white)
        self.faces={}
        for key,x,title in self.face_specs:
            self.box(key+'/Case',(x,.23,.49),(.40,.085,.24),self.blue)
            self.box(key+'/Stand',(x,.26,.24),(.045,.045,.40),self.steel)
            self.box(key+'/Foot',(x,.24,.052),(.28,.19,.024),self.dark)
            self.faces[key]=InstrumentFace(self,key,(x,.183,.49),.38,title,('NO SAMPLE',), emissive=True)
        self.build_apparatus()
        UsdLux.DomeLight.Define(self.stage,self.root_path+'/Sky').CreateIntensityAttr(700)
        light=UsdLux.RectLight.Define(self.stage,self.root_path+'/Softbox');light.CreateIntensityAttr(1200);light.CreateWidthAttr(1.4);light.CreateHeightAttr(1.)
        UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0,-.3,1.9))
        self.set_state({});return self
    def camera_view(self,view):
        if view in self.faces:return self.faces[view].camera()
        if view=='overview':return ([1.25,-1.9,1.5],[0,0,.76])
        if view in ('reactor','sample_rack'):return ([.65,-.95,1.12],[0,-.13,.63])
        raise ValueError('unknown instrument camera')
    face_specs=(('reaction_trace',-.42,'COUPLED ASSAY'),('readings',.04,'TIME / ABSORBANCE'))
    def build_apparatus(self):
        self.box('Photometer/Body',(-.38,-.14,.14),(.37,.29,.20),self.blue)
        self.box('Photometer/SampleLid',(-.38,-.14,.248),(.12,.13,.016),self.white)
        self.box('Rack/Base',(.10,-.17,.065),(.28,.14,.05),self.steel)
        for j in range(6):
            self._mesh('Rack/Cuvette'+str(j),place(geo.rectangular_vessel((.016,.016,.05),.001),-.01+j*.042,-.17,.115),self.glass)
        self.box('Dispenser/Base',(.49,-.17,.06),(.13,.18,.04),self.blue)
        self.box('Dispenser/Column',(.49,-.12,.21),(.03,.03,.30),self.steel)
        self.box('Dispenser/Head',(.49,-.19,.35),(.08,.15,.05),self.white)
        self.cylinder('Dispenser/Tip',(.49,-.24,.287),.003,.08,self.steel)
        self.box("Dispenser/Console",(.48,-.272,.112),(.20,.036,.144),self.blue)
        self.status=InstrumentFace(self,'SampleStatus',(.48,-.30,.13),.20,'SAMPLE',('EMPTY',))
        for j,label in enumerate(('SUBSTRATE','INTERMEDIATE','TARGET','REPORTER')):
            x=-.53+j*.16
            self.cylinder('Reagents/Bottle'+str(j),(x,-.35,.105),.026,.13,self.white)
            self.cylinder('Reagents/Cap'+str(j),(x,-.35,.178),.027,.016,self.blue)
            InstrumentFace(self,'ReagentLabel'+str(j),(x,-.378,.10),.12,label,('STOCK',))
    def set_state(self,state):
        byid={r['reading_id']:r for r in state.get('displayed',[])};events=state.get('events',[])
        event=events[-1] if events else None;rr=[byid[i] for i in event['ids']] if event else []
        pairs=[(rr[j]['value'],rr[j+1]['value']) for j in range(0,len(rr),2)]
        caption='event '+str(event['index']) if event else 'NO SAMPLE'
        self.faces['reaction_trace'].set_plot([v[0] for v in pairs],[v[1] for v in pairs],x_label='time (s)',y_label='absorbance (AU)',caption=caption)
        self.faces['readings'].set_table([(f'{t:.1f}',f'{a:.4f}') for t,a in pairs],heading='s          AU',caption=caption)
        s=state.get('sample') or {};self.status.set((str(s.get('sample_id','EMPTY')),'REPORTER '+('NEW' if state.get('repairs') else 'ORIGINAL')))
