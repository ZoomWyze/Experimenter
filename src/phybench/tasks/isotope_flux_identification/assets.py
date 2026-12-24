"""Mass-spectrometer bench; images consume recorded ion areas only."""
from pathlib import Path
import tempfile
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.circuit.assets import CircuitBench

class IsotopeFluxIdentificationBench(CircuitBench):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs);self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(tempfile.gettempdir())/'isotope_flux_faces_v1';self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,mat):return self._mesh(name,place(geo.rounded_box(size,min(size)/12),*center),mat)
    def build(self):
        self.m=self._materials();self.build_environment();self.shell=self.materials.preview('InstrumentShell',(.12,.19,.24),roughness=.6);self.metal=self.materials.preview('VacuumSteel',(.60,.63,.65),metallic=.7,roughness=.4);self.white=self.materials.preview('Polymer',(.8,.85,.82),roughness=.5);self.liquid=self.materials.preview('VialBlue',(.12,.45,.65),roughness=.35);self.faces={}
        for view,x,title in [('isotope_cluster',-.35,'ISOTOPE CLUSTER'),('fragment_spectrum',.35,'ION AREA READOUT')]:
            self.box(view+'/Case',(x,.17,.64),(.64,.10,.34),self.shell);self.box(view+'/Post',(x,.2,.30),(.04,.04,.53),self.metal);self.box(view+'/Foot',(x,.12,.055),(.30,.22,.03),self.shell);self.faces[view]=InstrumentFace(self,view,(x,.112,.64),.62,title,('NO INJECTION',), emissive=True)
        from phybench.labkit.laboratory import mount_feet
        mount_feet(self, "MassSpec/Analyzer", .16, -.15, .44, .17, .04, .05)
        mount_feet(self, "MassSpec/Source", -.17, -.15, .075, .12, .04, .05)
        self.box('MassSpec/Analyzer',(.16,-.15,.17),(.52,.24,.24),self.white);self.box('MassSpec/Source',(-.17,-.15,.15),(.12,.17,.20),self.metal)
        self.box("MassSpec/Coupling",(-.105,-.15,.18),(.01,.05,.05),self.metal)
        self._mesh('MassSpec/TransferLine',geo.tube([(-.30,-.24,.18),(-.25,-.2,.18),(-.21,-.15,.18)],.005,segments=12),self.metal)
        self.box('Rack/Base',(-.43,-.22,.07),(.22,.17,.06),self.shell)
        for i in range(12):
            x=-.50+(i%4)*.045;y=-.26+(i//4)*.055
            self._mesh('Rack/Vial'+str(i),place(geo.lathe([(0,0),(.017,0),(.017,.07),(.013,.08),(0,.08)],segments=24),x,y,.10),self.liquid)
            self.box('Rack/Cap'+str(i),(x,y,.184),(.034,.034,.013),self.white)
        self.box("Rack/Stem",(-.53,-.304,.145),(.018,.012,.100),self.metal)
        self.faces['tracer_rack']=InstrumentFace(self,'TracerState',(-.43,-.32,.25),.25,'TRACER',('NO ALIQUOT',))
        self.build_lights();self.set_state({});return self
    def camera_view(self,view):
        if view in self.faces:return self.faces[view].camera()
        if view in ('overview','instruments'):return ([1.35,-2.1,1.65],[0.,-.02,.83])
        raise ValueError('unknown instrument view')
    def set_state(self,state):
        events=state.get('events',[]);lookup={r['reading_id']:r for r in state.get('displayed',[])};event=events[-1] if events else None;rows=[lookup[i] for i in event['reading_ids']] if event else [];values=[r['value'] for r in rows];caption=event['event_id'] if event else 'No injection'
        self.faces['isotope_cluster'].set_plot(range(len(values)),values,x_label='M + carbon labels',y_label='Ion area (count)',caption=caption,x_range=(0,max(1,len(values)-1)),y_range=(0,max([1000]+values)))
        self.faces['fragment_spectrum'].set_table([(f"M+{r.get('mass_offset',0)}",f"{r['value']:.0f}") for r in rows],heading='M+ / count',caption=caption+' '+(event['channel'] if event else ''))
        samples=state.get('samples',[]);self.faces['tracer_rack'].set((samples[-1] if samples else 'NO ALIQUOT',f'{len(samples)} prepared'))
