"""Task instruments on reused laboratory furniture, metre-scale, display-only physics."""
from phybench.labkit.electrical import cable, socket
import os
from pathlib import Path
from pxr import UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place,update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from .instrument_panel import impedance_panel
from phybench.tasks.circuit.assets import CircuitBench as Base

BENCH_ORIGIN=(0.,0.,.47)
class ElectrochemicalImpedanceIdentificationBench(Base):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/'electrochemical_impedance_identification'
        self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,material):
        housing = name.endswith('/Case') or name in ('Supply/Body','Fluxmeter/Body','Workstation/Body','VoltageSupply/Body','LightSource/Body')
        radius = min(.008, min(size)/4) if housing else min(size)/10
        return self._mesh(name,place(geo.rounded_box(size,radius,corner_segments=8 if housing else 5),*center),material)
    def build(self):
        self.m=self._materials()
        self.build_environment()
        self.case=self.materials.plastic_shell('NewInstrumentShell',(.09,.16,.22),roughness=.55)
        self.steel=self.materials.brushed_metal('NewBrushedMetal',(.6,.64,.68),metallic=.7,roughness=.35)
        self.white=self.materials.preview('NewCeramic',(.85,.88,.86),roughness=.6)
        self.faces={}
        for view,x,title in self.face_specs:
            self.box(view+'/Case',(x,.08,.53),(.36,.10,.23),self.case)
            self.box(view+'/Stand',(x,.12,.245),(.045,.045,.41),self.steel)
            self.box(view+'/Foot',(x,.10,.052),(.25,.20,.024),self.materials.rubber_foot('InstrumentRubberFoot'))
            self.faces[view]=InstrumentFace(self,view,(x,.028,.53),.34,title,('NO SAMPLE',),emissive=True)
        self.box('Cell/Platform',(-.30,-.22,.055),(.24,.24,.03),self.case)
        # Open-front opaque vessel avoids nested-glass RTX blackening; geometry is a schematic cutaway.
        self._mesh('Cell/Vessel',place(geo.lathe([(0,0),(.062,0),(.062,.12),(.059,.12),(.059,.004),(0,.004)],segments=64),-.30,-.22,.07),self.white)
        liquid=self.materials.preview('Electrolyte',(.23,.52,.62),roughness=.4)
        self._mesh('Cell/Electrolyte',place(geo.lathe([(0,0),(.058,0),(.058,.075),(0,.075)],segments=64),-.30,-.22,.074),liquid)
        self.box('Cell/Support',(-.43,-.13,.19),(.02,.02,.28),self.steel)
        self.box('Cell/Clamp',(-.32,-.13,.32),(.24,.025,.025),self.steel)
        colors=[(.15,.15,.18),(.65,.18,.12),(.15,.35,.65)]
        for index,x in enumerate([-.34,-.30,-.26]):
            mat=self.materials.preview(f'ElectrodeColor{index}',colors[index],roughness=.4)
            self.box(f'Electrodes/Probe{index}',(x,-.22,.215),(.008,.008,.20),self.steel)
            self.box(f'Electrodes/Connector{index}',(x,-.22,.325),(.02,.02,.035),mat)
            end=(.28+index*.035,-.20,.206)
            socket(self,f'Workstation/Socket{index}',end,mat)
            cable(self,f'Leads/Wire{index}',[(x,-.22,.3425),(x,-.27,.35),
                  (x,-.39-index*.008,.043),(.56+index*.012,-.39-index*.008,.043),
                  (.56+index*.012,-.20,.043),(.56+index*.012,-.20,.218),end],mat,radius=.002)
        self.box('Workstation/Body',(.35,-.23,.12),(.30,.22,.16),self.case)
        self.cell_face=InstrumentFace(self,'ConnectionStatus',(.35,-.342,.13),.27,'CELL / AC',('DISCONNECTED',))
        self.faces['electrode_cell']=self.cell_face
        self.build_lights()
        self._state={};self.set_state({});return self
    face_specs=(('nyquist_plot',-.42,'NYQUIST'),('bode_plot',0.,'BODE MAGNITUDE'),('impedance_meter',.42,'IMPEDANCE'))
    def set_state(self,state):
        import math
        self._state=state;rows=state.get('displayed',[]);events=state.get('events',[]);byid={r['reading_id']:r for r in rows}
        points=[]
        for e in events:
            if e['kind']!='cell':continue
            if not all(k in byid for k in e['reading_ids']):continue
            values={byid[k]['instrument']:byid[k]['value'] for k in e['reading_ids']}
            if set(values)!={'frequency_hz','z_real','z_imag'}:continue
            points.append((values['frequency_hz'],values['z_real'],values['z_imag']))
        self.faces['nyquist_plot'].set_plot([p[1] for p in points],[-p[2] for p in points],x_label='Re Z (ohm)',y_label='-Im Z (ohm)',caption='Acquired points')
        self.faces['bode_plot'].set_plot([math.log10(p[0]) for p in points],[math.hypot(p[1],p[2]) for p in points],x_label='log10 f (Hz)',y_label='|Z| (ohm)',caption='Acquired points')
        event=events[-1] if events else None
        complete=bool(event and len(event['reading_ids'])==3 and all(i in byid for i in event['reading_ids']))
        latest=[byid[i] for i in event['reading_ids']] if complete else []
        self.faces['impedance_meter'].set_image(impedance_panel(latest,event if complete else None))
        self.cell_face.set((str(state.get('connection') or 'DISCONNECTED').upper(),
            f"Current AC = {state.get('amplitude',5):.2f} mV",f"Current f = {state.get('frequency',100):.4f} Hz",
            f"Clock {state.get('elapsed_s',0):.1f} s"))
    def camera_view(self,view):
        if view in self.faces:return self.faces[view].camera()
        if view in ('overview','instruments'):return ([1.1,-1.65,1.35],[0.,.02,.70])
        raise ValueError('unknown instrument camera')
