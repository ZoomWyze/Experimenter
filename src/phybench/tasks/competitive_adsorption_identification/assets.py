"""Supported cartridge, physically connected feeds and dual-channel detector."""
from pathlib import Path
import os
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from .instrument_panel import detector_table
from phybench.tasks.coupled_assay_diagnosis.assets import CoupledAssayDiagnosisBench as Base
class CompetitiveAdsorptionIdentificationBench(Base):
    face_specs=(('breakthrough',-.46,'EFFLUENT TRACE A'),('effluent_a',0.,'DETECTOR A'),('effluent_b',.46,'DETECTOR B'))
    def __init__(self,*a,texture_dir=None,texture_resolver=None,**kw):
        super().__init__(*a,texture_dir=texture_dir,texture_resolver=texture_resolver,**kw)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/'competitive-adsorption-v1'
    def build_apparatus(self):
        self.box('Column/Base',(0,-.16,.06),(.20,.20,.04),self.steel)
        self.box('Column/Support',(.08,-.10,.25),(.025,.025,.38),self.steel)
        self.cylinder('Column/Bottom',(0,-.16,.10),.035,.03,self.blue)
        self._mesh('Column/Wall',place(geo.lathe([(.034,0),(.034,.26),(.031,.26),(.031,0)],segments=48),0,-.16,.115),self.glass)
        for j in range(3):
            self.cylinder('Column/Packing'+str(j),(0,-.16,.156+j*.086),.029,.080,self.white)
            self.box('Column/Clamp'+str(j),(.04,-.13,.156+j*.086),(.08,.025,.015),self.steel)
        self.cylinder('Column/Top',(0,-.16,.39),.035,.03,self.blue)
        for j,x in enumerate([-.50,-.30]):
            self.cylinder('Feed'+str(j)+'/Bottle',(x,-.17,.14),.045,.20,self.white)
            self.cylinder('Feed'+str(j)+'/Cap',(x,-.17,.247),.046,.014,self.blue)
            self.box('Pump'+str(j),(x,-.34,.09),(.13,.13,.10),self.blue)
            self._mesh('Tube'+str(j),geo.tube([(x,-.17,.25),(x,-.34,.25),(x,-.34,.11),(-.12,-.34,.11),(-.12,-.16,.39),(0,-.16,.39)],.004,segments=12),self.steel)
            InstrumentFace(self,'FeedLabel'+str(j),(x,-.217,.14),.09,'FEED '+('A' if j==0 else 'B'),('STOCK',))
        self.box('Detector/Case',(.28,-.24,.12),(.18,.18,.16),self.blue)
        self._mesh('EffluentTube',geo.tube([(0,-.16,.10),(.28,-.16,.10),(.28,-.24,.12)],.004,segments=12),self.steel)
        self.cylinder('Waste/Bottle',(.56,-.20,.14),.05,.20,self.white)
        self._mesh('Waste/Tube',geo.tube([(.37,-.24,.12),(.44,-.24,.12),(.44,-.20,.28),(.56,-.20,.28),(.56,-.20,.22)],.004,segments=12),self.steel)
        self.status=InstrumentFace(self,'CartridgeStatus',(.12,-.40,.15),.22,'CARTRIDGE',('EMPTY',))
        self.box('CartridgeStatus/Case',(.12,-.36,.15),(.24,.07,.14),self.blue)
        self.box('CartridgeStatus/Foot',(.12,-.36,.065),(.18,.12,.05),self.steel)
    def set_state(self,state):
        rows={r['reading_id']:r for r in state.get('displayed',[])};events=state.get('events',[])
        event=events[-1] if events else None;rr=[rows[i] for i in event['ids']] if event else []
        caption='event '+str(event['index']) if event else 'NO ACQUISITION'
        for inst in ('effluent_a','effluent_b'):
            selected=[r for r in rr if r['instrument']==inst]
            self.faces[inst].set_image(detector_table(self.faces[inst].title,selected,caption))
        selected=[r for r in rr if r['instrument']=='effluent_a']
        self.faces['breakthrough'].set_plot([r['time_min'] for r in selected],[r['value'] for r in selected],x_label='time (min)',y_label='A (mmol/L)',caption=caption)
        self.status.set((str(state.get('cartridge',0)),f"{state.get('flow',.04):.3f} L/min"))
    def camera_view(self,view):
        if view=='column':return ([.6,-1.1,1.2],[0,-.16,.69])
        return super().camera_view(view)
