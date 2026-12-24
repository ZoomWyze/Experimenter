"""Procedural meter-scale apparatus; displays consume recorded observations only."""
import math,os
from pathlib import Path
from pxr import UsdGeom,Gf
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.circuit.assets import CircuitBench
BENCH_ORIGIN=(0.,0.,.47)

class ViscoelasticRecoveryIdentificationBench(CircuitBench):

    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/self.__class__.__name__
        self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,material):return self._mesh(name,place(geo.rounded_box(size,min(size)/12),*center),material)
    def build(self):
        self.m=self._materials();self.build_environment()
        self.shell=self.materials.preview('Shell',(.10,.18,.23),roughness=.6)
        self.metal=self.materials.preview('Metal',(.58,.61,.64),metallic=.7,roughness=.4)
        self.polymer=self.materials.preview('Polymer',(.62,.27,.12),roughness=.7)
        self.faces={}
        for view,x,title in self.face_specs:
            self.box(view+'/Case',(x,.18,.48),(.50,.12,.29),self.shell)
            self.box(view+'/Stand',(x,.22,.24),(.04,.04,.42),self.metal)
            self.box(view+'/Foot',(x,.18,.055),(.28,.22,.03),self.shell)
            self.faces[view]=InstrumentFace(self,view,(x,.115,.48),.48,title,('NO SAMPLE',), emissive=True)
        self.build_apparatus();self.build_lights();self.set_state({});return self
    def camera_view(self,view):
        if view==self.apparatus_view:return ([.42,-.90,1.05],[0.,-.26,.68])
        if view in self.faces:return self.faces[view].camera()
        if view in ('overview','instruments'):return ([1.2,-1.9,1.55],[0.,-.03,.72])
        raise ValueError('unknown instrument view')

    face_specs=(('displacement_gauge',-.29,'CREEP READOUT'),('response_plot',.29,'RECOVERY TRACE'))
    apparatus_view='specimen'
    def build_apparatus(self):
        self.box('Frame/Base',(0,-.27,.065),(.42,.25,.05),self.shell)
        for i,x in enumerate([-.13,.13]):self.box('Frame/Column'+str(i),(x,-.27,.25),(.025,.04,.34),self.metal)
        self.box('Frame/Crosshead',(0,-.27,.42),(.29,.055,.035),self.metal)
        self.box('ForceActuator',(0,-.27,.35),(.065,.065,.11),self.shell)
        self.box('LoadCell',(0,-.27,.275),(.045,.045,.04),self.metal)
        for i,z in enumerate((.16,.24)):
            self.box(f"Frame/Jaw{i}",(0,-.289,z),(.038,.003,.021),self.shell)
            for j,x in enumerate((-.011,.011)):
                screw = geo.lathe([(0,0),(.004,0),(.004,.003),(0,.003)],segments=6)
                self._mesh(f"Frame/Bolt{i}_{j}",place(screw,x,-.2905,z,
                           rotations=(("x",90),)),self.metal)
        self.box('UpperGrip',(0,-.27,.24),(.04,.035,.03),self.metal)
        # Gauge length exactly 50 mm; 2 mm x 5 mm cross section = 10 mm^2.
        self.box('SpecimenGauge',(0,-.27,.20),(.005,.002,.05),self.polymer)
        self.box('LowerGrip',(0,-.27,.16),(.04,.035,.03),self.metal)
        self.box('LowerSupport',(0,-.27,.115),(.06,.065,.06),self.metal)
        self.box("Frame/ProbeArm",(.112,-.305,.20),(.06,.032,.015),self.metal)
        self.box('OpticalProbe',(.08,-.31,.20),(.035,.045,.06),self.shell)
        self.box("Frame/CardClip",(-.10,-.398,.09),(.14,.012,.025),self.metal)
        self.faces['specimen_label']=InstrumentFace(self,'SampleLabel',(-.10,-.405,.14),.17,'SPECIMEN',('50 mm / 10 mm2',))
    def set_state(self,state):
        rows=state.get('displayed',[]);latest={r['instrument']:r['value'] for r in rows}
        if latest:self.faces['displacement_gauge'].set((f"F {latest['force']:.3f} N",f"t {latest['time']:.2f} s",f"dx {latest['extension']:.4f} mm"))
        else:self.faces['displacement_gauge'].set(('NO ACQUISITION',))
        events=[e for e in state.get('events',[]) if e['specimen']==state.get('specimen',0)]
        lookup={r['reading_id']:r for r in rows}
        self.faces['response_plot'].set_plot([lookup[e['reading_ids'][1]]['value'] for e in events],[lookup[e['reading_ids'][2]]['value'] for e in events],x_label='Time (s)',y_label='Extension (mm)',caption='Current specimen')
        self.faces['specimen_label'].set(('Specimen '+str(state.get('specimen',0)), '50 mm / 10 mm2'))
