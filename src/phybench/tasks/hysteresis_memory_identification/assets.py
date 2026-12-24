"""Task-specific physical apparatus; plots use only recorded instrument displays."""
import os,math
import numpy as np
from pxr import Sdf
from phybench.labkit.electrical import cable, socket
from pathlib import Path
from PIL import Image,ImageDraw
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.labkit.textures import font
from phybench.tasks.circuit.assets import CircuitBench
BENCH_ORIGIN=(0.,0.,.47)

def winding_path(turns, start_angle, end_angle):
    """One continuous insulated winding around a rectangular toroidal core.

    The 30 mm cross-section radius clears the core's 17.5 mm half-width and
    half-height, including its corners. Two sectors leave room for the cradle.
    Turn counts describe visual geometry, not the scientific calibration.
    """
    t=np.linspace(0,1,turns*160+1)
    theta=start_angle+(end_angle-start_angle)*t
    phi=np.pi/2+2*np.pi*turns*t
    radial=.0725+.030*np.cos(phi)
    return np.column_stack((radial*np.cos(theta),-.24+radial*np.sin(theta),
                            .1155+.030*np.sin(phi)))

class HysteresisMemoryIdentificationBench(CircuitBench):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/self.__class__.__name__
        self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,material):
        housing = name.endswith('/Case') or name in ('Supply/Body','Fluxmeter/Body','Workstation/Body','VoltageSupply/Body','LightSource/Body')
        radius = min(.008, min(size)/4) if housing else min(size)/12
        return self._mesh(name,place(geo.rounded_box(size,radius,corner_segments=8 if housing else 5),*center),material)
    def build(self):
        self.m=self._materials();self.build_environment()
        self.shell=self.materials.plastic_shell('InstrumentShell',(.09,.16,.22),roughness=.6)
        self.metal=self.materials.brushed_metal('BrushedMetal',(.55,.59,.62),metallic=.7,roughness=.4)
        self.white=self.materials.plastic_shell('Polymer',(.85,.86,.82),roughness=.7)
        self.faces={}
        for view,x,title in self.face_specs:
            self.box(view+'/Case',(x,.13,.48),(.50,.12,.29),self.shell)
            self.box(view+'/Stand',(x,.18,.27),(.045,.045,.40),self.metal)
            self.box(view+'/Foot',(x,.13,.055),(.30,.22,.03),self.materials.rubber_foot('InstrumentRubberFoot'))
            self.faces[view]=InstrumentFace(self,view,(x,.065,.48),.48,title,('NO SAMPLE',),emissive=True)
        copper=self.materials.preview('Copper',(.65,.28,.10),metallic=.65,roughness=.4)
        core=self.materials.preview('MagneticCore',(.16,.18,.19),metallic=.3,roughness=.5)
        self.box('Magnet/Base',(0,-.24,.06),(.30,.25,.04),self.shell)
        # Cradle raises the core so the continuous underpasses clear the base.
        for side in (-1,1):
            self.box('Magnet/Cradle'+str(int(side>0)),(0,-.24+side*.0725,.089),
                     (.022,.018,.018),self.white)
        self._mesh('Magnet/Core',place(geo.lathe([(.055,0),(.09,0),(.09,.035),(.055,.035),(.055,0)],segments=80),0,-.24,.098),core)
        self.box('Supply/Body',(-.43,-.24,.12),(.25,.22,.16),self.shell)
        self.box('Fluxmeter/Body',(.43,-.24,.12),(.25,.22,.16),self.shell)
        drive_mat=self.materials.preview('DriveInsulation',(.52,.035,.015),roughness=.65)
        sense_mat=self.materials.preview('SenseInsulation',(.035,.20,.38),roughness=.65)
        for name,turns,angles,x,material in (
            ('Drive',11,(2*math.pi/3,4*math.pi/3),-.43,drive_mat),
            ('Sense',9,(-math.pi/3,math.pi/3),.43,sense_mat)):
            path=winding_path(turns,*angles)
            mesh=cable(self,'Winding/'+name,path,material,radius=.0011,centerline=path)
            mesh.GetPrim().CreateAttribute('electrical:winding',Sdf.ValueTypeNames.String).Set(name)
            mesh.GetPrim().CreateAttribute('electrical:visualTurns',Sdf.ValueTypeNames.Int).Set(turns)
            sign=-1 if x<0 else 1
            # Each winding's two ends connect to two independent device terminals.
            for i,p in enumerate((path[0],path[-1])):
                y=-.18 if p[1]>-.24 else -.30
                end=(x,y,.206)
                socket(self,('Supply' if name=='Drive' else 'Fluxmeter')+'/Terminal'+str(i),
                       end,self.metal,support_z=.20)
                route=[p,(sign*.18,p[1],.16),(sign*.24,p[1],.043),
                       (sign*.28,y,.043),(sign*.28,y,.222),(x,y,.222),end]
                cable(self,'Leads/'+name+str(i),route,material,radius=.0011)
        self.box("Connection/Holder",(0,-.387,.045),(.26,.028,.010),self.shell)
        self.faces['coil_sample']=InstrumentFace(self,'Connection',(0,-.40,.12),.28,'TOROID',('SAMPLE',))
        self.build_lights();self.set_state({});return self
    def camera_view(self,view):
        if view=='coil_sample':return ([.32,-.75,1.12],[0.,-.26,.56])
        if view in self.faces:return self.faces[view].camera()
        if view in ('overview','instruments'):return ([1.2,-1.9,1.45],[0.,-.03,.70])
        raise ValueError('unknown instrument view')
    face_specs=(('hysteresis_scope',-.29,'HYSTERESIS'),('flux_meter',.29,'TRACE CURSOR'))
    def set_state(self,state):
        rows=state.get('displayed',[]);events=state.get('events',[])
        if events:
            ids=set(events[-1]['reading_ids']);rows=[x for x in rows if x['reading_id'] in ids]
        pairs=[(rows[i]['value'],rows[i+1]['value']) for i in range(0,len(rows)-1,2)]
        self.faces['hysteresis_scope'].set_plot([x for x,y in pairs],[y for x,y in pairs],x_label='H (A/m)',y_label='B (T)',caption='Current segment')
        page=int(state.get('display_page',0));selected=pairs[page*18:(page+1)*18]
        self.faces['flux_meter'].set_table([(f'{x:.0f}',f'{y:.4f}') for x,y in selected],heading='H(A/m) / B(T)',caption=f'Samples {page*18} onward')
        self.faces['coil_sample'].set((state.get('connection','sample').upper(),'History retained'))
