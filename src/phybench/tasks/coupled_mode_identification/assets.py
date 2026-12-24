"""Procedural meter-scale apparatus; displays consume recorded observations only."""
import math,os
from pathlib import Path
from pxr import UsdGeom,Gf
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.circuit.assets import CircuitBench
from .instrument_panel import lockin_panel
BENCH_ORIGIN=(0.,0.,.47)

class CoupledModeIdentificationBench(CircuitBench):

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

    face_specs=(('dual_displacement',-.29,'TWO PROBE LOCK-IN'),('response_plot',.29,'FREQUENCY RESPONSE'))
    apparatus_view='coupled_carts'
    def spring(self,name,x0,x1):
        points=[(x0+(x1-x0)*i/100,-.27+.008*math.sin(16*math.pi*i/100),.145+.008*math.cos(16*math.pi*i/100)) for i in range(101)]
        self._mesh(name,geo.tube(points,.0012,segments=8),self.metal)
    def build_apparatus(self):
        self.box('Track/Base',(0,-.27,.07),(.95,.22,.05),self.shell)
        for i,y in enumerate([-.31,-.23]):self.box('Track/Rail'+str(i),(0,y,.105),(.87,.008,.02),self.metal)
        self.box('Cart1',(-.20,-.27,.145),(.10,.10,.06),self.polymer)
        self.box('Cart2',(.08,-.27,.145),(.10,.10,.06),self.polymer)
        self.box('AttachmentBox',(.33,-.27,.16),(.18,.16,.12),self.shell)
        self.box('LeftAnchor',(-.42,-.27,.145),(.02,.12,.10),self.metal)
        self.spring('SpringLeft',-.40,-.25);self.spring('SpringCoupling',-.15,.03);self.spring('AttachmentLink',.13,.24)
        self.box('RearAnchor',(.08,-.07,.145),(.12,.02,.10),self.metal)
        self.box('RearAnchorFoot',(.08,-.07,.0675),(.12,.06,.055),self.metal)
        points=[(.08+.008*math.sin(16*math.pi*i/80),-.22+.14*i/80,.145+.008*math.cos(16*math.pi*i/80)) for i in range(81)]
        self._mesh('SpringGround2',geo.tube(points,.0012,segments=8),self.metal)
        self.box('DriveActuator',(-.20,-.42,.145),(.07,.08,.07),self.shell)
        self.box('DriveActuatorFoot',(-.20,-.42,.075),(.07,.08,.07),self.metal)
        self.box('Probe1',(-.20,-.16,.18),(.04,.04,.06),self.metal)
        self.box('Probe2',(.08,-.16,.18),(.04,.04,.06),self.metal)
        for name,x in (('Probe1',-.20),('Probe2',.08)):
            self.box(name+'Stand',(x,-.16,.095),(.025,.025,.11),self.metal)
        self.box('AttachmentFoot',(.33,-.27,.0975),(.18,.16,.005),self.metal)
        self.box("Settings/Mast",(.295,-.427,.069),(.031,.022,.058),self.metal)
        self.box("Settings/Shoe",(.295,-.427,.046),(.21,.068,.012),self.metal)
        self.box("Settings/Case",(.295,-.427,.187),(.324,.05,.178),self.metal)
        self.faces['settings']=InstrumentFace(self,'DriveSettings',(.295,-.455,.187),.30,'DRIVE / MASS',('0.50 Hz','0.0010 N','0.000 kg'))
    def set_state(self,state):
        rows=state.get('displayed',[]);latest={r['instrument']:r['value'] for r in rows};s=state.get('settings',dict(frequency=.5,force=.001,drive=0,added_mass=0.))
        if latest:self.faces['dual_displacement'].set_image(lockin_panel(rows[-4:]))
        else:self.faces['dual_displacement'].set(('NO ACQUISITION',))
        self.faces['settings'].set((f"{s['frequency']:.2f} Hz / port {s['drive']}",f"{s['force']:.4f} N",f"Added {s['added_mass']:.3f} kg"))
        events=[e for e in state.get('events',[]) if e['settings']['drive']==s['drive'] and e['settings']['added_mass']==s['added_mass']]
        lookup={r['reading_id']:r for r in rows}
        self.faces['response_plot'].set_plot([e['settings']['frequency'] for e in events],[lookup[e['reading_ids'][0]]['value'] for e in events],x_label='Frequency (Hz)',y_label='Probe 1 real (mm)',caption='Same drive and mass')
