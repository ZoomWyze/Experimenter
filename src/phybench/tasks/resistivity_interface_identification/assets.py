"""Task-specific physical geometry. Only acquired display records drive screens."""
import os,math
from pathlib import Path
from pxr import UsdLux,Gf
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place,update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.circuit.assets import CircuitBench
BENCH_ORIGIN=(0.,0.,.47)
class ResistivityInterfaceIdentificationBench(CircuitBench):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/'resistivity_interface_identification'
        self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,mat):return self._mesh(name,place(geo.rounded_box(size,min(size)/10),*center),mat)
    def build(self):
        self.m=self._materials();self.faces={}
        ground=self.materials.preview('SurveyGround',(.36,.40,.275),roughness=1.)
        self.box('Field/Ground',(0,0,-.52),(48,24,.10),ground)
        # Surface relief is uniform across the survey. It carries no subsurface data.
        border = self.materials.preview("Gravel",(.51,.50,.41),roughness=.97)
        self.box("Field/Verge",(0,-1.42,-.469),(39,3.8,.002),border)
        for x in (-18.45,18.45):
            name = "West" if x < 0 else "East"
            self.box(f"Field/{name}Staff",(x,0,.03),(.070,.070,1.),self.m["ceramic"])
            for i in range(3):
                self.box(f"Field/{name}Band{i}",(x,0,-.025+i*.21),(.072,.072,.10),self.m["red"])
        self.box('Field/Tape',(0,-.18,-.463),(36,.06,.01),self.m['ceramic'])
        for j in range(19):
            x=-18+2*j
            self.box('Electrodes/Stake'+str(j),(x,0,-.33),(.025,.025,.48),self.m['steel'])
            self.box('Electrodes/Cap'+str(j),(x,0,-.08),(.065,.065,.04),self.m['red'])
            self.box('Field/Tick'+str(j),(x,-.18,-.454),(.035,.08,.008),self.m['black'])
        for name,x,title in [('instruments',-.45,'FOUR ELECTRODE METER'),('sounding_plot',.45,'ACQUIRED SOUNDING')]:
            self.box(name+'/Case',(x,-3,.55),(.78,.15,.41),self.m['meter_case'])
            for side,dx in [('Left',-.25),('Right',.25)]:self.box(name+'/Leg'+side,(x+dx,-3,-.02),(.035,.05,.90),self.m['steel'])
            self.faces[name]=InstrumentFace(self,name,(x,-3.08,.55),.75,title,('NO ACQUISITION',), emissive=True)
            for side,dx in (("Left",-.25),("Right",.25)):
                self.box(name+"/Sled"+side,(x+dx,-3,-.46),(.085,.56,.020),self.m['black'])
        self.box("ArrayFrame/Header",(0,-3.12,1.06),(.88,.05,.45),self.m["meter_case"])
        for j,x in enumerate((-.33,.33)):
            self.box(f"ArrayFrame/Bracket{j}",(x,-3.039,.815),(.033,.046,.21),self.m["steel"])
            self.box(f"ArrayFrame/Lug{j}",(x,-3.069,.90),(.033,.060,.04),self.m["steel"])
        self.box("Connections/Block",(0,-2.92,.40),(.32,.06,.066),self.m["black"])
        self.layout_face=InstrumentFace(self,'ArrayConnections',(0,-3.15,1.06),.85,'SELECTED WENNER ARRAY',('A / M / N / B','Metres along the surface'))
        self.leads=[]
        for j in range(4):self.leads.append(self._mesh('Connections/Lead'+str(j),geo.tube([(j*.06-.09,-2.9,.4),(j*.06-.09,-.3,-.42),(j*2-3,0,-.05)],.006,segments=8),self.m['red'] if j in (0,3) else self.m['black']))
        light=UsdLux.DomeLight.Define(self.stage,self.root_path+'/SurveyDaylight');light.CreateIntensityAttr(1000)

        self.set_state({});return self
    def set_state(self,state):
        self._state=state;rows=state.get('displayed',[]);events=state.get('events',[]);byid={r['reading_id']:r for r in rows}
        vals={r['instrument']:r['value'] for r in rows}
        c=state.get('center',0.);a=state.get('spacing',4.);positions=[c-1.5*a,c-.5*a,c+.5*a,c+1.5*a]
        self.layout_face.set((f"A {positions[0]:+.0f}m   M {positions[1]:+.0f}m",f"N {positions[2]:+.0f}m   B {positions[3]:+.0f}m",f"c={c:+.0f}m   a={a:.0f}m"))
        from phybench.labkit.electrical import rounded_route
        for j,x in enumerate(positions):
            start = j*.06-.09
            lane = -.40 - .085*j
            path = [(start,-2.89,.4),(start,-2.79,.39),(start,-2.62,-.464),
                    (start,lane,-.464),(x,lane,-.464),(x,-.06,-.464),(x,0,-.08)]
            update_mesh(self.leads[j],geo.tube(rounded_route(path,.07),.006,segments=12))
        if vals:self.faces['instruments'].set((f"c {vals['center_m']:+.3f} m   a {vals['spacing_m']:.3f} m",f"I {vals['current_ma']:+.3f} mA",f"V {vals['voltage_mv']:+.3f} mV"))
        else:self.faces['instruments'].set(('NO ACQUISITION','Voltage division 0.001 mV'))
        points=[]
        for e in events:
            v={byid[k]['instrument']:byid[k]['value'] for k in e['reading_ids']};points.append((v['spacing_m'],v['voltage_mv']/v['current_ma']))
        self.faces['sounding_plot'].set_plot([x for x,y in points],[y for x,y in points],x_label='Spacing (m)',y_label='V/I (ohm)',caption='Raw: varying c, I; offset',connect=False)

    def camera_view(self,view):
        if view in self.faces:return self.faces[view].camera()
        if view=='electrode_layout':return self.layout_face.camera()
        if view=='overview':return ([22,-30,22],[0,-.5,0])

        raise ValueError('unknown instrument view')
