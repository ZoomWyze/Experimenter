"""Single-pass membrane apparatus, SI geometry; scientific area .010m2."""
from pxr import Gf,UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.coupled_assay_diagnosis.assets import CoupledAssayDiagnosisBench as Base
from .display import lines
BENCH_ORIGIN=(0.,0.,.47)
TEXTURE_VERSION=1
class MembraneTransportIdentificationBench(Base):
    face_specs=(('pressure_flow',-.48,'PRESSURE / FEED'),('chemistry_balance',0.,'PERMEATE COLLECTOR'),('response_plot',.48,'COLLECTION HISTORY'))
    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        if kw.get('texture_dir') is None:self.instrument_texture_dir=self.instrument_texture_dir.parent/'membrane-transport-v1'
    def build_apparatus(self):
        self.box('Pump/Base',(-.50,-.10,.08),(.22,.23,.08),self.blue)
        self.cylinder('Pump/Piston',(-.50,-.10,.155),.045,.07,self.steel)
        self.box('Feed/Support',(-.50,-.32,.0565),(.14,.14,.033),self.dark)
        self._mesh('Feed/Bottle',place(geo.lathe([(0,0),(.047,0),(.047,.10),(.022,.125),(.022,.14)],segments=48),-.50,-.32,.073),self.white)
        self.cylinder('Feed/Cap',(-.50,-.32,.22),.026,.018,self.blue)
        self.status=InstrumentFace(self,'FeedLabel',(-.50,-.37,.13),.14,'STANDARD FEED',('600 mL',))
        # .10 x .10 active membrane between pressure-rated flanges.
        self.box('Cell/Foot',(-.12,-.15,.055),(.23,.23,.03),self.dark)
        self.box('Cell/LowerFlange',(-.12,-.15,.09),(.15,.15,.04),self.steel)
        self.box('Cell/ActiveMembrane',(-.12,-.15,.112),(.10,.10,.002),self.white)
        self.box('Cell/UpperFlange',(-.12,-.15,.136),(.15,.15,.045),self.steel)
        for i,x in enumerate((-.18,-.06)):
            for j,y in enumerate((-.21,-.09)):self.cylinder(f'Cell/Bolt{i}{j}',(x,y,.15),.008,.07,self.dark)
        self.box("Cell/Nameplate",(-.12,-.271,.095),(.19,.012,.107),self.blue)
        self.cell_label=InstrumentFace(self,'CellLabel',(-.12,-.278,.095),.18,'FLAT MEMBRANE',('0.010 m2',))
        for name,pts in [('Feed',[(-.5,-.10,.19),(-.30,-.10,.19),(-.20,-.15,.14)]),('Permeate',[(-.05,-.15,.11),(.15,-.15,.11),(.28,-.25,.20)]),('Retentate',[(-.12,-.07,.14),(-.12,.04,.16),(.51,.04,.16),(.51,-.11,.20)])]:
            self._mesh('Tubing/'+name,geo.tube(pts,.005,segments=16),self.blue)
        self.box('Balance/Base',(.28,-.25,.07),(.19,.18,.06),self.blue)
        self.cylinder('Balance/Pan',(.28,-.25,.109),.07,.012,self.steel)
        self._mesh('Collector/Cup',place(geo.lathe([(.035,0),(.035,.07),(.038,.075),(.04,.075),(.04,0)],segments=48),.28,-.25,.115),self.white)
        self._mesh('Waste/Vessel',place(geo.lathe([(.05,0),(.05,.13),(.055,.13),(.055,0)],segments=48),.51,-.13,.04),self.white)
        self.cylinder('Valve/Stem',(.50,.04,.20),.012,.1,self.steel)
        self.box('Valve/Handle',(.50,.04,.255),(.10,.02,.014),self.dark)
    def set_state(self,state):
        for key,values in lines(state).items():self.faces[key].set(values)
        rows={r['reading_id']:r for r in state.get('displayed',[])};events=state.get('events',[])
        self.faces['response_plot'].set_plot([e['index']+1 for e in events],[rows[e['ids'][4]]['value'] for e in events],x_label='collection event',y_label='collected mass (g)',caption='independent immutable records',connect=False)
        self.status.set(('bottle remaining',f"{state.get('remaining',0.):.0f} mL"))
    def camera_view(self,view):
        if view=='membrane_cell':return ([.70,-1.05,1.15],[-.06,-.16,.61])
        return super().camera_view(view)
