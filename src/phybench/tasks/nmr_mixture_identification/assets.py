"""Instrument geometry and display-only scientific state. Texture revision 2."""
from pathlib import Path
import tempfile
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.circuit.assets import CircuitBench

class NmrMixtureIdentificationBench(CircuitBench):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(tempfile.gettempdir())/'nmr_mixture_faces_v1'
        self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,mat):return self._mesh(name,place(geo.rounded_box(size,min(size)/12),*center),mat)
    def build(self):
        self.m=self._materials();self.build_environment();self.shell=self.materials.preview('Shell',(.10,.17,.23),roughness=.6);self.white=self.materials.preview('Cryostat',(.83,.87,.9),metallic=.2,roughness=.4);self.metal=self.materials.preview('Steel',(.45,.5,.55),metallic=.7,roughness=.4);self.glass=self.materials.preview('TubePolymer',(.25,.65,.7),roughness=.3)
        self.faces={}
        for view,x,title in [('spectrum',-.35,'NMR WINDOW INTEGRALS'),('correlation_map',.35,'TRANSFER READOUT')]:
            self.box(view+'/Case',(x,.15,.64),(.64,.10,.34),self.shell);self.box(view+'/Post',(x,.18,.30),(.04,.04,.53),self.metal);self.box(view+'/Foot',(x,.10,.055),(.30,.22,.03),self.shell);self.faces[view]=InstrumentFace(self,view,(x,.092,.64),.62,title,('NO ACQUISITION',), emissive=True)
        self.box('Magnet/Base',(0,-.12,.06),(.34,.30,.04),self.shell)
        self._mesh('Magnet/Cryostat',place(geo.lathe([(.04,.08),(.15,.08),(.16,.13),(.16,.34),(.14,.39),(.04,.39),(.04,.08)],segments=64),0,-.12,0),self.white)
        self._mesh('Magnet/InnerBore',place(geo.lathe([(.035,.12),(.04,.12),(.04,.39),(.035,.39),(.035,.12)],segments=40),0,-.12,0),self.shell)
        from phybench.labkit.precision_hardware import collar
        for j,z in enumerate((.136,.322)):
            self._mesh(f"Magnet/Band{j}",place(collar(.16,.163,.012),0,-.12,z),self.metal)
        self._mesh("Magnet/FeedGuide",place(collar(.035,.056,.026),0,-.12,.39),self.shell)
        self._mesh("Magnet/FeedLip",place(collar(.035,.058,.005),0,-.12,.416),self.metal)
        for i in range(4):
            x=-.44+.035*i
            self._mesh(f"Samples/TubeCap{i}",place(geo.lathe([(0,0),(.008,0),
                       (.008,.013),(0,.013)],segments=32),x,-.25,.195),self.metal)
            self._mesh('Samples/Tube'+str(i),place(geo.lathe([(0,0),(.007,0),(.007,.12),(0,.12)],segments=24),x,-.25,.075),self.glass)
        self.box('Samples/Rack',(-.39,-.25,.065),(.18,.08,.05),self.shell)
        self.box("Samples/Post",(-.468,-.286,.112),(.015,.012,.06),self.shell)
        self.faces['sample_rack']=InstrumentFace(self,'SampleState',(-.39,-.30,.19),.23,'SAMPLE',('NMR MIXTURE',))
        self.box('Console/Body',(.40,-.22,.13),(.28,.25,.17),self.shell)
        self._mesh('Probe/Cable',geo.tube([(.26,-.22,.13),(.18,-.2,.10),(.12,-.12,.12)],.004,segments=10),self.metal)
        self.build_lights();self.set_state({});return self
    def camera_view(self,view):
        if view in self.faces:return self.faces[view].camera()
        if view in ('overview','instruments'):return ([1.35,-2.1,1.65],[0.,-.02,.83])
        raise ValueError('unknown instrument view')
    def set_state(self,state):
        events=state.get('events',[]);lookup={r['reading_id']:r for r in state.get('displayed',[])};event=events[-1] if events else None;rows=[lookup[i] for i in event['reading_ids']] if event else [];values=[r['value'] for r in rows]
        caption=event['event_id'] if event else 'No acquisition'
        self.faces['spectrum'].set_plot(range(len(values)),values,x_label='Window ID',y_label='Integral (a.u.)',caption=caption,x_range=(0,5))
        settings=event['settings'] if event else (-1,.023,0,-1);header=f'a={settings[0]} t={settings[1]:.3f}s b={settings[2]:.2f} d={settings[3]:.3f}s'
        self.faces['correlation_map'].set_table([(str(r.get('window','')),f"{r['value']:.1f}") for r in rows],heading='Window / a.u.',caption=caption+' '+header)
        self.faces['sample_rack'].set(('MIXTURE LOADED','Calibrated windows'))
