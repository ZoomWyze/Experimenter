"""Task-local apparatus using shared fluid-bench geometry helpers; metres, Z up."""
from pathlib import Path
import os
from pxr import Gf,UsdGeom,UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
from phybench.labkit.fluid_bench import FluidBench as Base
TEXTURE_VERSION=1
class ReactorMixingDiagnosisBench(Base):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kw):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kw)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/'reactor_mixing_diagnosis-v1'
        self.instrument_texture_resolver=texture_resolver or str
    def build(self):
        m=self.materials
        self.steel=m.preview('Steel',(.60,.65,.68),metallic=.75,roughness=.35)
        self.blue=m.preview('Housing',(.06,.20,.28),roughness=.55)
        self.white=m.preview('Ceramic',(.83,.86,.85),roughness=.6)
        self.dark=m.preview('Rubber',(.04,.05,.06),roughness=.7)
        self.glass=m.preview('FrostedGlass',(.64,.78,.81),roughness=.35,opacity=.55)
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
        if view in ('reactor','sample_rack'):return ([.12,-1.67,1.36],[.055,-.08,.735])
        raise ValueError('unknown instrument camera')
    face_specs=(('reaction_trace',-.48,'REACTION RESPONSE'),('tracer_trace',0.,'TRACER RESPONSE'),('readings',.48,'EFFLUENT READINGS'))
    def build_apparatus(self):
        for j,(x,radius,height,label) in enumerate(((-.28,.048,.056,'CELL 1 / 0.4 L'),(0,.048,.056,'CELL 2 / 0.4 L'),(.23,.038,.044,'POCKET / 0.2 L'))):
            self.box('Cells/Base'+str(j),(x,-.12,.065),(.15,.15,.05),self.blue)
            self.cylinder('Cells/Bottom'+str(j),(x,-.12,.095),radius+.003,.01,self.steel)
            self._mesh('Cells/Wall'+str(j),place(geo.lathe([(radius,0),(radius,height),(radius+.002,height),(radius+.002,0)],segments=48),x,-.12,.10),self.glass)
            self.cylinder('Cells/Liquid'+str(j),(x,-.12,.10+height/2),radius-.002,height-.003,self.water)
            self.cylinder('Cells/Lid'+str(j),(x,-.12,.105+height),radius+.004,.012,self.blue)
            self.cylinder('Cells/Shaft'+str(j),(x,-.12,.14+height),.003,.10,self.steel)
            self.box('Cells/Motor'+str(j),(x,-.12,.20+height),(.055,.055,.04),self.blue)
            InstrumentFace(self,'CellLabel'+str(j),(x,-.204,.075),.112,label,('SEALED',))
        for j,(a,b) in enumerate(((-.28,0.),(0.,.23))):
            self._mesh('Exchange/Tube'+str(j),geo.tube([(a,-.12,.12),(a,-.25,.153),(b,-.25,.153),(b,-.12,.12)],.004,segments=12),self.steel)
        for j,x in enumerate((-.55,.51)):
            self.box('Feed/Pump'+str(j),(x,-.14,.10),(.13,.15,.12),self.blue)
            self._mesh('Feed/Tube'+str(j),geo.tube([(x,-.14,.13),(x,-.03,.22),(-.28 if j==0 else 0.,-.03,.22),(-.28 if j==0 else 0.,-.12,.18)],.004,segments=12),self.steel)
        self.box("Controls/Base",(.507,-.35,.0575),(.31,.052,.035),self.dark)
        self.status=InstrumentFace(self,'Controls',(.507,-.37,.16),.34,'FLOW / FEED / MIXER',('NO RUN',))
    def set_state(self,state):
        byid={r['reading_id']:r for r in state.get('displayed',[])};events=state.get('events',[])
        event=events[-1] if events else None;rr=[byid[i] for i in event['ids']] if event else []
        pairs=[(rr[j]['value'],rr[j+1]['value'],rr[j+2]['value']) for j in range(0,len(rr),3)]
        caption='event '+str(event['index']) if event else 'NO SAMPLE'
        for view,idx,label in [('reaction_trace',1,'A (mol/L)'),('tracer_trace',2,'tracer (mol/L)')]:
            self.faces[view].set_plot([v[0] for v in pairs],[v[idx] for v in pairs],x_label='time (min)',y_label=label,caption=caption)
        self.faces['readings'].set_table([(f'{t:.2f} A',f'{a:.4f}') for t,a,z in pairs]+[(f'{t:.2f} T',f'{z:.4f}') for t,a,z in pairs],heading='min / ch    mol/L',caption=caption)
        self.status.set((f"q = {state.get('flow',.4):.2f} L/min",f"feed = {state.get('feed',.6):.2f} mol/L",f"mixer = {state.get('speed',1.):.2f}"))
