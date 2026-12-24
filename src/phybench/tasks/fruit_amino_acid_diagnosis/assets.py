"""Fruit extraction and SPE equipment on the shared chemistry environment.

Dimensions are presentation dimensions in metres, not analytical calibration.
Only displayed instrument records are drawn on the analyzer.
"""
from pxr import UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
from phybench.tasks.titration.assets import TitrationBench


class FruitAminoAcidDiagnosisBench(TitrationBench):
    def __init__(self, stage, root_path, **kwargs):
        if kwargs.get('texture_dir'):
            self.instrument_texture_dir = kwargs['texture_dir']
            self.instrument_texture_resolver = kwargs.get('texture_resolver') or str
        super().__init__(stage, root_path, **kwargs)

    def build(self):
        self.m = self._m()
        self.build_environment()
        UsdGeom.Imageable(self.stage.GetPrimAtPath(self.bench_path + '/Environment/LabRecord')).GetVisibilityAttr().Set('invisible')
        case = self.materials.preview('PrepCase', (.15, .20, .24), roughness=.5)
        panel = self.materials.preview('PrepPanel', (.73, .78, .79), roughness=.6)
        self._mesh('Extractor/Bath', place(geo.rounded_box((.28,.23,.12),.012),-.36,.12,.177),case)
        self._mesh("Extractor/Plinth",place(geo.rounded_box((.26,.21,.077),.005),-.36,.12,.0785),panel)
        self._mesh('Extractor/Lid', place(geo.rounded_box((.26,.21,.012),.005),-.36,.12,.243),panel)
        self.extractor = InstrumentFace(self,'Extractor/Display',(-.36,-.001,.177),.25,'SAMPLE MASS / g',[])
        self._mesh('SPE/Base', place(geo.rounded_box((.30,.17,.03),.006),.02,.13,.055),case)
        self._mesh('SPE/Rail', place(geo.rounded_box((.30,.035,.025),.005),.02,.13,.32),panel)
        for i in range(3):
            x=-.08+i*.10
            self._mesh(f'SPE/Support{i}',geo.tube([(x,.19,.07),(x,.19,.32),(x,.10,.32),(x,.10,.307)],.004,segments=16),self.m['stainless'])
            self._mesh(f'SPE/Cartridge{i}',place(geo.lathe([(0,0),(.012,0),(.012,.09),(.010,.09),(.010,.003),(0,.003)]),x,.10,.22),self.m['glass'])
            self._mesh(f'SPE/Bed{i}',place(geo.lathe([(0,0),(.009,0),(.009,.028),(0,.028)]),x,.10,.23),panel)
            self._mesh(f'SPE/Outlet{i}',geo.tube([(x,.10,.22),(x,.10,.185)],.002,segments=12),self.m['ptfe'])
            self._mesh(f'SPE/Fraction{i}',place(geo.lathe([(0,0),(.017,0),(.017,.08),(.015,.08),(.015,.002),(0,.002)]),x,.10,.07),self.m['glass'])
        for label,x,y,h in (("SPE",.02,-.005,.19),("Rack",.055,-.321,.112)):
            self._mesh(label+"/Console",place(geo.rounded_box((.27 if label=="SPE" else .205,.028,h),.004),x,y,.04+h/2),case)
        self.column = InstrumentFace(self,'SPE/Status',(.02,-.02,.16),.25,'FRACTION VOLUME / mL',[])
        self._mesh('Analyzer/Case',place(geo.rounded_box((.33,.24,.21),.012),.40,.10,.145),case)
        self.analyzer = InstrumentFace(self,'Analyzer/Display',(.40,-.021,.16),.30,'TEACHING PEAK DETECTOR',[])
        self._mesh('Rack/Base',place(geo.rounded_box((.65,.13,.03),.005),0,-.23,.055),panel)
        for i in range(8):
            x=-.28+i*.08
            self._mesh(f'Rack/Vial{i}',place(geo.lathe([(0,0),(.012,0),(.012,.055),(.010,.055),(.010,.002),(0,.002)]),x,-.23,.07),self.m['glass'])
        self.rack = InstrumentFace(self,'Rack/Status',(.055,-.336,.096),.19,'SAMPLE ID / STAGE',[])
        self.build_lights()
        self.set_state({})
        return self

    def set_state(self,state):
        rows={r['instrument']:r for r in state.get('instrument_records',[])}
        def line(key,digits,unit):
            return f"{rows[key]['value']:.{digits}f} {unit}" if key in rows else '----'
        self.extractor.set([line('mass_g',2,'g'),f"Sample {rows.get('mass_g',{}).get('sample_id','--')}"])
        self.column.set([line('volume_ml',1,'mL'),f"Cartridge {state.get('column_id','--')}"])
        self.analyzer.set([line('peak_area',0,'area') + f" / S{rows.get('peak_area',{}).get('sample_id','--')}", line('color_au',3,'AU') + f" / S{rows.get('color_au',{}).get('sample_id','--')}"])
        samples=state.get('samples',[])
        active=next((s for s in samples if s['id']==state.get('sample_id')),None)
        self.rack.set([f"Sample {active['id']}" if active else 'No sample',active['stage'] if active else 'Ready'])

    def camera_view(self,view):
        # Look over the front sample rack rather than through its status face.
        if view == 'column':
            return ([.02,-.55,.95],[.02,-.02,.59])
        face={'extractor':self.extractor,'column':self.column,'sample_rack':self.rack,'analyzer':self.analyzer}.get(view)
        return face.camera() if face else ([.9,-1.2,1.25],[0,.06,.62])


FruitPrepBench = FruitAminoAcidDiagnosisBench
