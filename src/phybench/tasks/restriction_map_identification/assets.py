"""Task-specific physical apparatus; plots use only recorded instrument displays."""
import os,math
from pathlib import Path
from PIL import Image,ImageDraw
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.labkit.textures import font
from phybench.tasks.circuit.assets import CircuitBench
BENCH_ORIGIN=(0.,0.,.47)

class RestrictionMapIdentificationBench(CircuitBench):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/self.__class__.__name__
        self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,material):return self._mesh(name,place(geo.rounded_box(size,min(size)/12),*center),material)
    def build(self):
        self.m=self._materials();self.build_environment()
        self.shell=self.materials.preview('InstrumentShell',(.09,.16,.22),roughness=.6)
        self.metal=self.materials.preview('BrushedMetal',(.55,.59,.62),metallic=.7,roughness=.4)
        self.white=self.materials.preview('Polymer',(.85,.86,.82),roughness=.7)
        self.faces={}
        for view,x,title in self.face_specs:
            self.box(view+'/Case',(x,.13,.48),(.50,.12,.29),self.shell)
            self.box(view+'/Stand',(x,.18,.24),(.045,.045,.40),self.metal)
            self.box(view+'/Foot',(x,.13,.055),(.30,.22,.03),self.shell)
            self.faces[view]=InstrumentFace(self,view,(x,.065,.48),.48,title,('NO SAMPLE',), emissive=True)
        blue=self.materials.preview('BlueLight',(.08,.35,.75),roughness=.45)
        self._mesh('Electrophoresis/Tank',place(geo.rectangular_vessel((.34,.26,.10),.004),0,-.23,.09),self.shell)
        self.box('Electrophoresis/Gel',(0,-.23,.14),(.28,.20,.015),self.white)
        self.box('Electrophoresis/BlueLight',(0,-.23,.15),(.27,.19,.008),blue)
        for i in range(8):self.box(f'Gel/Well{i}',(-.115+i*.033,-.15,.159),(.018,.008,.01),self.shell)
        from phybench.labkit.laboratory import mount_feet
        mount_feet(self, "Rack", -.43, -.22, .19, .12, .04, .05)
        mount_feet(self, "Recovery", .43, -.23, .19, .15, .04, .0425)
        self.box('Rack/Frame',(-.43,-.22,.08),(.25,.18,.06),self.white)
        for i in range(6):
            self._mesh(f'Rack/Tube{i}',place(geo.lathe([(0,0),(.008,0),(.009,.06),(0,.06)],segments=24),-.52+(i%3)*.08,-.26+(i//3)*.08,.11),blue)
        self.box('Recovery/Tray',(.43,-.23,.06),(.25,.21,.035),self.white)
        self.box('Recovery/Blade',(.43,-.22,.079),(.10,.015,.003),self.metal)
        self.faces['reaction_rack']=InstrumentFace(self,'RackStatus',(-.43,-.318,.16),.25,'TUBES',('READY',))
        self.box("Recovery/Clip",(.43,-.328,.084),(.21,.012,.018),self.metal)
        self.faces['recovery_station']=InstrumentFace(self,'RecoveryStatus',(.43,-.34,.15),.25,'RECOVERY',('0.80 yield',))
        self.build_lights();self.set_state({});return self
    def camera_view(self,view):
        if view in self.faces:return self.faces[view].camera()
        if view in ('overview','instruments'):return ([1.2,-1.9,1.45],[0.,-.03,.70])
        raise ValueError('unknown instrument view')
    face_specs=(('gel',-.29,'GEL IMAGER'),('band_table',.29,'BAND CURSORS'))
    def set_state(self,state):
        rows=state.get('displayed',[]);events=state.get('events',[])
        if events:
            ids=set(events[-1]['reading_ids']);rows=[x for x in rows if x['reading_id'] in ids]
        pairs=[(rows[i]['value'],rows[i+1]['value']) for i in range(0,len(rows)-1,2)]
        image=Image.new('RGB',(1024,512),(247,251,252));d=ImageDraw.Draw(image)
        d.rectangle((218,85,842,465),fill=(12,18,28))
        d.rectangle((0,0,1023,75),fill=(217,236,240))
        d.text((30,20),'GEL: migration / mass signal',font=font(39,bold=True),fill=(0,84,98))
        for mm in range(20,91,10):
            y=450-(mm-20)*5;d.line((240,y,820,y),fill=(35,45,50),width=1);d.text((120,y-15),str(mm),font=font(29,bold=True),fill=(13,34,52))
        for distance,mass in pairs:
            y=450-(distance-20)*5;br=min(255,70+int(mass));d.rectangle((340,y-2,700,y+2),fill=(30,br,80))
        d.text((30,470),'mm; one displayed lane',font=font(27),fill=(13,34,52))
        self.faces['gel']._bind_image(image,('gel-v1',pairs))
        self.faces['band_table'].set_table([(f'{x:.1f}',f'{y:.1f}') for x,y in pairs],heading='mm / ng',caption=f"Lane {events[-1]['lane'] if events else '-'} | band order by size")
        self.faces['reaction_rack'].set((f"Tubes {state.get('tube_count',0)}",f"Stock {state.get('remaining',12)}"))
        self.faces['recovery_station'].set(('Yield 0.80',f"Lanes {state.get('lane_count',0)}"))
