"""Task instruments on reused laboratory furniture, metre-scale, display-only physics."""
import os
from pathlib import Path
from pxr import UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place,update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.titration.assets import TitrationBench as Base

BENCH_ORIGIN=(0.,0.,.47)
class EnzymeInhibitionIdentificationBench(Base):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/'enzyme_inhibition_identification'
        self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,material):
        return self._mesh(name,place(geo.rounded_box(size,min(size)/10),*center),material)
    def build(self):
        self.m=self._m()
        self.build_environment()
        UsdGeom.Imageable(self.stage.GetPrimAtPath(self.bench_path+'/Environment/LabRecord')).GetVisibilityAttr().Set('invisible')
        self.case=self.materials.preview('NewInstrumentShell',(.09,.16,.22),roughness=.55)
        self.steel=self.materials.preview('NewBrushedMetal',(.6,.64,.68),metallic=.7,roughness=.35)
        self.white=self.materials.preview('NewCeramic',(.85,.88,.86),roughness=.6)
        self.faces={}
        for view,x,title in self.face_specs:
            self.box(view+'/Case',(x,.08,.53),(.36,.10,.23),self.case)
            self.box(view+'/Stand',(x,.12,.245),(.045,.045,.41),self.steel)
            self.box(view+'/Foot',(x,.10,.052),(.25,.20,.024),self.case)
            self.faces[view]=InstrumentFace(self,view,(x,.028,.53),.34,title,('NO SAMPLE',), emissive=True)
        self.box('Photometer/Body',(-.40,-.23,.12),(.30,.25,.16),self.case)
        self.box('Photometer/Lid',(-.40,-.23,.207),(.11,.12,.014),self.white)
        self.box('Rack/Body',(.18,-.23,.065),(.24,.12,.05),self.steel)
        self.cuvettes=[]
        glass=self.materials.glass_window('FrostedCuvette',depth=.001,roughness=.08)
        for index in range(6):
            x=.08+index*.04
            mesh=self._mesh(f'Rack/Cuvette{index}',place(geo.rectangular_vessel((.014,.014,.052),.001),x,-.23,.116),glass)
            self.cuvettes.append(mesh)
        self.box('Dispenser/Stand',(.49,-.22,.055),(.13,.16,.03),self.case)
        self.box('Dispenser/Column',(.49,-.18,.18),(.03,.03,.25),self.steel)
        self.box('Dispenser/Head',(.49,-.23,.29),(.08,.12,.05),self.white)
        self.box('Dispenser/Tip',(.49,-.27,.235),(.003,.003,.06),self.steel)
        self.box("Rack/FrontPlate",(.17,-.294,.105),(.234,.014,.13),self.case)
        self.sample_face=InstrumentFace(self,'SampleControls',(.17,-.302,.105),.22,'CUVETTE',('EMPTY',))
        self.faces['sample_rack']=self.sample_face
        for index,(label,detail) in enumerate([('SUBSTRATE','10 mM'),('INHIBITOR','5 mM'),('BUFFER','Fixed pH'),('ENZYME','20 uL dose')]):
            x=-.18+index*.14
            self._mesh(f'Reagents/Bottle{index}',place(geo.lathe([(0,0),(.026,0),(.026,.09),(.014,.11),(.014,.13),(0,.13)]),x,-.050,.04),self.white)
            self.box(f'Reagents/Cap{index}',(x,-.050,.18),(.032,.032,.02),self.case)
            InstrumentFace(self,f'ReagentLabel{index}',(x,-.078,.09),.10,label,(detail,))
        self.build_lights()
        self._state={};self.set_state({});return self
    face_specs=(('reaction_trace',-.42,'KINETIC ABSORBANCE'),('kinetic_values',0.,'TIME / ABSORBANCE'),('spectrophotometer',.42,'PHOTOMETER'))
    def set_state(self,state):
        from .instrument_panel import event_records,panel
        self._state=state;rows=state.get('displayed',[]);events=state.get('events',[])
        byid={r['reading_id']:r for r in rows};event=next((e for e in reversed(events) if e['kind']=='kinetic'),None)
        records=event_records(event,byid);pairs=[(records[j]['value'],records[j+1]['value']) for j in (0,2,4)] if records else []
        self.faces['reaction_trace'].set_plot([p[0] for p in pairs],[p[1] for p in pairs],x_label='time (s)',y_label='absorbance (AU)',caption=event['event_id'] if records else 'NO COMPLETE RECORD')
        self.faces['kinetic_values'].set_image(panel(records,event,kinetic=True))
        latest=events[-1] if events else None;last_records=event_records(latest,byid)
        self.faces['spectrophotometer'].set_image(panel(last_records,latest))
        sample=state.get('sample') or {}
        self.sample_face.set((sample.get('sample_id','EMPTY'),f"S stock {sample.get('substrate',0):.1f} uL",f"I stock {sample.get('inhibitor',0):.1f} uL"))
    def camera_view(self,view):
        if view in self.faces:return self.faces[view].camera()
        if view in ('overview','instruments'):return ([1.1,-1.65,1.35],[0.,.02,.70])
        raise ValueError('unknown instrument camera')
