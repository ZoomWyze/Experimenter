"""Metre-scale goniometer and peak locator using the shared laboratory furniture."""
from pathlib import Path
import os
import math
from pxr import Gf,UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.coupled_assay_diagnosis.assets import CoupledAssayDiagnosisBench as Base
class PowderLatticeIdentificationBench(Base):
    face_specs=(('diffractogram',-.43,'PEAK LOCATOR'),('peak_readings',.03,'CENTROID RECORDS'))
    def __init__(self,*a,texture_dir=None,texture_resolver=None,**kw):
        super().__init__(*a,texture_dir=texture_dir,texture_resolver=texture_resolver,**kw)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/'powder-lattice-v1'
    def build_apparatus(self):
        self.box('Goniometer/Base',(0,-.16,.075),(.47,.38,.07),self.steel)
        self.cylinder('Goniometer/Turntable',(0,-.16,.13),.13,.04,self.blue)
        self.cylinder('Goniometer/Spindle',(0,-.16,.21),.012,.12,self.steel)
        self.cylinder('Sample/Holder',(0,-.16,.275),.035,.012,self.white)
        self.cylinder('Sample/Powder',(0,-.16,.283),.025,.004,self.dark)
        self.box('Source/Foot',(-.44,-.17,.065),(.22,.24,.05),self.steel)
        self.box('Source/Shield',(-.44,-.17,.20),(.18,.18,.22),self.blue)
        self.box('Source/Collimator',(-.30,-.17,.275),(.10,.03,.03),self.steel)
        self.detector=UsdGeom.Xform.Define(self.stage,self.bench_path+'/Detector')
        self.detector.AddTranslateOp().Set(Gf.Vec3d(0,-.16,.13));self.rotation=self.detector.AddRotateZOp()
        self.box('Detector/Arm',(.17,0,.01),(.34,.026,.02),self.steel)
        self.box('Detector/Stand',(.30,0,.075),(.025,.025,.13),self.steel)
        self.box('Detector/Head',(.30,0,.145),(.09,.07,.09),self.blue)
        self.box('StandardTray',(.52,-.25,.055),(.15,.18,.03),self.steel)
        self.cylinder('StandardSample',(.52,-.25,.08),.035,.02,self.white)
        self.status=InstrumentFace(self,'Settings',(.52,-.35,.20),.24,'GONIOMETER',('READY',))
        self.box('Settings/Case',(.52,-.30,.20),(.26,.09,.14),self.blue)
        self.box('Settings/Stand',(.52,-.28,.10),(.03,.03,.12),self.steel)
        self.box('Settings/Foot',(.52,-.28,.05),(.15,.16,.02),self.dark)
    def set_state(self,state):
        rows={r['reading_id']:r for r in state.get('displayed',[])};events=state.get('events',[])
        event=events[-1] if events else None;rr=[rows[i] for i in event['ids']] if event else []
        caption=f"scan{event['index']} {event['sample']} {event['wavelength']:.5f}nm {event['start']:g}-{event['stop']:g} {event['mode']}" if event else 'NO SCAN'
        self.faces['peak_readings'].set_table([(f'p{j:02d}',f"{r['value']:.2f}") for j,r in enumerate(rr)],heading='Peak / deg',caption=caption)
        angles=[r['value'] for r in rr]
        self.faces['diffractogram'].set_plot(angles,[1.]*len(angles),x_label='2theta (deg)',y_label='located peak',caption=caption,connect=False,x_range=(event['start'],event['stop']) if event else (18,48),y_range=(0,1.2))
        angle=state.get('stop',48);self.rotation.Set(float(angle))
        self.status.set((state.get('sample','unknown').upper(),f"{state.get('wavelength',.15406):.5f} nm"))
    def camera_view(self,view):
        if view=='goniometer':return ([.85,-1.2,1.12],[0,-.16,.69])
        return super().camera_view(view)
