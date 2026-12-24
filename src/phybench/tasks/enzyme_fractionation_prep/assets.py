"""Salt fractionation bench with centrifuge, thermostat, assay, balance and dialysis."""
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.coupled_assay_diagnosis.assets import CoupledAssayDiagnosisBench as Base
from .display import lines
BENCH_ORIGIN=(0.,0.,.47)
TEXTURE_VERSION=1
class EnzymeFractionationPrepBench(Base):
    face_specs=(('assay',-.38,'CALIBRATED PROTEIN / ACTIVITY'),('product',.25,'RETAINED PRODUCT'))
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        if kw.get('texture_dir') is None:self.instrument_texture_dir=self.instrument_texture_dir.parent/'enzyme-fractionation-v1'
    def build_apparatus(self):
        self.box('Centrifuge/Body',(-.48,-.13,.12),(.28,.26,.16),self.blue)
        self.cylinder('Centrifuge/Lid',(-.48,-.13,.209),.108,.018,self.white)
        self.cylinder('Centrifuge/Hub',(-.48,-.13,.222),.018,.014,self.dark)
        self.box('Thermostat/Bath',(-.13,-.13,.10),(.25,.22,.12),self.steel)
        self.box('Thermostat/Water',(-.13,-.13,.165),(.20,.17,.01),self.water)
        self.box('Rack/Base',(-.13,-.32,.06),(.34,.10,.04),self.blue)
        for i in range(6):
            x=-.27+i*.056
            self._mesh(f'Rack/Tube{i}',place(geo.lathe([(.005,0),(.012,.02),(.012,.085),(.014,.085),(.014,.02),(.007,0)],segments=24),x,-.32,.08),self.white)
            self.cylinder(f'Rack/Cap{i}',(x,-.32,.171),.015,.012,self.blue)
        self.box('Photometer/Body',(.20,-.13,.10),(.24,.23,.12),self.blue)
        self.box('Photometer/Lid',(.20,-.13,.17),(.09,.11,.02),self.white)
        self.box('Balance/Base',(-.50,-.34,.06),(.19,.13,.04),self.blue)
        self.cylinder('Balance/Pan',(-.50,-.34,.089),.055,.018,self.steel)
        self.cylinder('Salt/WeighBoat',(-.50,-.34,.103),.035,.01,self.white)
        self.box('Dialysis/Stirrer',(.51,-.19,.06),(.19,.20,.04),self.blue)
        self._mesh('Dialysis/Bath',place(geo.lathe([(.058,0),(.058,.105),(.062,.105),(.062,0)],segments=48),.51,-.19,.08),self.white)
        self.cylinder('Dialysis/Liquid',(.51,-.19,.17),.055,.012,self.water)
        self.cylinder('Dialysis/RetainedBag',(.51,-.19,.175),.018,.08,self.white)
        self.box('Dialysis/BagClip',(.51,-.19,.22),(.05,.012,.015),self.dark)
        self.dialysis_status=InstrumentFace(self,'DialysisStatus',(.51,-.26,.13),.16,'DIALYSIS',('EMPTY',))
    def set_state(self,state):
        for k,v in lines(state).items():self.faces[k].set(v)
        self.dialysis_status.set(('SAMPLE LOADED' if state.get('dialysis') else 'EMPTY',f"buffer {state.get('buffer_used',0):.1f} mL"))
    def camera_view(self,view):
        if view=='fractionation':return ([.15,-1.1,1.25],[-.25,-.19,.61])
        if view=='dialysis':return ([.85,-.80,1.05],[.51,-.19,.62])
        return super().camera_view(view)
