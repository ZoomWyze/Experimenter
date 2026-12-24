"""Rebuildable RTX bench for a mass-spring damping and response experiment."""
from __future__ import annotations
from phybench.labkit.asset_finish import author_apparatus_mesh
import math, os
from pathlib import Path
from typing import Any
import numpy as np
from pxr import Gf, UsdGeom, UsdLux
from phybench.labkit import geometry as geo
from phybench.labkit.usd import MaterialLibrary, author_mesh, place, update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from .instrument_panel import paired_panel,decay_panel

BENCH_ORIGIN=(0.0,0.0,0.47)
DISPLAY_CENTERS={
    "frequency_generator":(-0.48,-0.18,0.31), "motion_sensor":(0.20,-0.015,0.85),
    # Put the two plot panels on separate x-lines of sight.  A shared x
    # coordinate made the near response housing occlude the free-decay plot
    # when the decay camera approached from the front of the bench.
    "decay_plot":(0.25,-0.18,0.36), "response_plot":(0.67,-0.18,0.36),
}

class DampedOscillatorIdentificationBench:
    def __init__(self, stage, root_path: str, *, texture_dir=None, texture_resolver=None, quality="realtime"):
        self.surface_texture_dir = texture_dir
        self.surface_texture_resolver = texture_resolver or str
        self.stage,self.root_path=stage,root_path; self.bench_path=root_path+"/Bench"
        UsdGeom.Xform.Define(stage,self.bench_path).AddTranslateOp().Set(Gf.Vec3d(*BENCH_ORIGIN))
        self._display_state = {}
        self.materials=MaterialLibrary(stage,root_path+"/Looks",str,quality=quality)
        if texture_dir is not None:
            self.instrument_texture_dir=Path(texture_dir); self.instrument_texture_resolver=texture_resolver or str
        else:
            self.instrument_texture_dir=Path(os.environ.get("PHYBENCH_STUDIO_CAPTURE_ROOT","/tmp"))/"instrument-textures"/"damped_oscillator_identification"
            self.instrument_texture_resolver=str
    def _mesh(self,name,data,material): return author_apparatus_mesh(self, name, data, material)
    def box(self,name,center,size,mat): return self._mesh(name,place(geo.rounded_box(size,min(size)/8),*center),mat)
    def build(self):
        m=self.materials
        table=m.preview("Table",(.035,.045,.055),roughness=.32); steel=m.preview("Steel",(.55,.60,.65),metallic=.8,roughness=.25)
        blue=m.preview("Instrument",(.04,.16,.30),roughness=.35); red=m.preview("Mass",(.72,.08,.04),roughness=.32); gold=m.preview("Spring",(.75,.65,.20),metallic=.8,roughness=.22)
        black=m.preview("Rubber",(.015,.02,.025)); white=m.preview("Scale",(.9,.9,.82))
        self.box("Table",(0,0,.025),(1.75,.85,.05),table); self.box("Frame/Base",(-.10,.10,.0775),(1.45,.30,.055),steel)
        self.box("Frame/LeftPost",(-.74,.10,.52),(.055,.055,.88),steel); self.box("Frame/RightPost",(.54,.10,.52),(.055,.055,.88),steel)
        self.box("Frame/Top",(-.10,.10,.95),(1.33,.055,.055),steel)
        self.box("Oscillator/Top",(-.18,.10,.88),(.25,.12,.045),blue)
        self.box("Frame/DriveBracket",(-.18,.10,.9125),(.125,.05,.020),steel)
        self._mesh("Oscillator/Chuck",place(geo.lathe(
            [(0,0),(.013,0),(.013,.009),(.019,.012),(.019,.0175),(0,.0175)]),
            -.132,.10,.84), steel)
        self.mass=UsdGeom.Xform.Define(self.stage,self.bench_path+"/Oscillator/Mass"); self.mass_op=self.mass.AddTranslateOp()
        self.box("Oscillator/MassBody",(-.18,.10,.54),(.22,.18,.18),red); self.mass_body=self.stage.GetPrimAtPath(self.bench_path+"/Oscillator/MassBody"); self.mass_body_op=UsdGeom.Xformable(self.mass_body).AddTranslateOp()
        spring_path=np.array([(-.18+.048*math.cos(t),.10+.048*math.sin(t),z) for t,z in zip(np.linspace(0,2*math.pi*8,65),np.linspace(.63,.84,65))])
        self.spring=self._mesh("Oscillator/Spring",geo.tube(spring_path,.010,segments=12),gold)
        self.box("Sensor/Rail",(.20,.10,.4875),(.035,.14,.765),blue); self.box("Sensor/Head",(.20,.10,.85),(.16,.17,.10),blue)
        self.box("Generator/Body",(-.48,-.035,.30),(.32,.22,.28),blue)
        self.box("Sensor/ScaleSpine",(.181,.0165,.55),(.032,.027,.575),black)
        self.box("Generator/Fascia",(-.48,-.1625,.31),(.318,.034,.18),black)
        for j, x in enumerate((-.59,-.37)):
            self.box(f"Generator/Pedestal{j}",(x,-.096,.105),(.055,.082,.11),steel)
            self.box(f"Generator/Pad{j}",(x,-.096,.054),(.068,.09,.008),black)
        for i in range(11): self.box(f"Sensor/Scale{i}",(.175,-.002,.28+i*.055),(.01,.01,.002),white)
        self.faces={}
        for view,title in (("frequency_generator","DRIVE"),("motion_sensor","SENSOR"),("decay_plot","FREE DECAY"),("response_plot","RESPONSE")):
            self.faces[view]=InstrumentFace(self,view,DISPLAY_CENTERS[view],.30,title,("NO SAMPLE",), emissive=True)
        self.box("Decay/DisplayHousing",(.25,-.14,.36),(.34,.06,.21),blue)
        self.box("Response/DisplayHousing",(.67,-.14,.36),(.34,.06,.21),blue)
        for x, name in ((.25, "Decay"), (.67, "Response")):
            self.box(name+"/Stand",(x,-.12,.16),(.045,.045,.22),steel)
            self.box(name+"/Foot",(x,-.12,.065),(.22,.18,.03),steel)
        from phybench.labkit.laboratory import instrument_base, signal_lead
        instrument_base(self, 1.75,.85,.05)
        signal_lead(self, "Drive",[
            (-.64,-.06,.31),(-.699,-.06,.31),(-.721,.059,.31),
            (-.721,.065,.892),(-.67,.065,.925),(-.36,.065,.925),
            (-.34,.065,.88),(-.305,.065,.88)],radius=.004)
        for j,x in enumerate((-.64,-.44)):
            self.box(f"Frame/Clip{j}",(x,.066,.925),(.018,.018,.016),black)
        for j,x in enumerate((.25,.67)):
            signal_lead(self,f"Recorder{j}",[
                (x,-.11,.36),(x,-.081,.36),(x,-.065,.119),
                (x-.035,-.065,.119),(x-.035,-.05,.092)])
        UsdLux.DomeLight.Define(self.stage,self.root_path+"/Sky").CreateIntensityAttr(700)
        light=UsdLux.RectLight.Define(self.stage,self.root_path+"/Softbox"); light.CreateIntensityAttr(1800); light.CreateWidthAttr(1.5); light.CreateHeightAttr(.9); UsdGeom.Xformable(light).AddTranslateOp().Set(Gf.Vec3d(0,-.45,1.7))
        self.set_state({}); return self
    def set_state(self,state:dict[str,Any]):
        self._display_state=state
        displayed=state.get('displayed') or []
        frequency=state.get('frequency_hz',0.);drive=state.get('drive_amplitude_mm',0.)
        driven=[r for r in displayed if r['instrument'] in ('frequency_hz','drive_amplitude_mm','response_amplitude_mm','phase_deg')][-4:]
        self.faces['frequency_generator'].set_image(paired_panel('CALIBRATED DRIVE READBACK',driven,
            [('frequency_hz','Frequency','.2f','Hz'),('drive_amplitude_mm','Drive F/k','.3f','mm')],
            f'Current settings: {frequency:.4f} Hz, {drive:.4f} mm'))
        self.faces['motion_sensor'].set_image(paired_panel('MOTION SENSOR READBACK',driven,
            [('response_amplitude_mm','Response','.3f','mm'),('phase_deg','Phase','.1f','deg')]))
        last_decay=next((e for e in reversed(state.get('events',[])) if e['kind']=='decay'),None)
        self._decay_records=([r for r in displayed if r.get('reading_id') in last_decay['reading_ids']] if last_decay else
            [r for r in displayed if r['instrument'] in ('decay_time_s','decay_amplitude_mm')][-18:])
        times=[r['value'] for r in self._decay_records if r['instrument']=='decay_time_s']
        decay_values=[r['value'] for r in self._decay_records if r['instrument']=='decay_amplitude_mm']
        self.faces['decay_plot'].set_plot(times,decay_values,x_label='time (s)',y_label='envelope (mm)',
            caption='Latest independent envelope',x_range=(0.,.8),y_range=(0.,1.01))
        event_map={e['event_id']:e for e in state.get('events',[])}
        responses=[r for r in displayed if r['instrument']=='response_amplitude_mm' and
            abs(event_map.get(r.get('event_id'),{}).get('drive_amplitude_mm',r.get('drive_amplitude_mm',-1))-drive)<1e-12]
        frequencies=[r.get('frequency_hz') for r in responses];values=[r['value'] for r in responses]
        self.faces['response_plot'].set_plot(frequencies,values,x_label='drive frequency (Hz)',y_label='response (mm)',
            caption=f'Selected drive {drive:.3f} mm',x_range=(2.,5.),y_range=(0.,max(1.,max(values,default=1.)*1.15)),connect=False)
        offset=min(max(decay_values[-1],0.),1.01)/1000. if decay_values else 0.
        self.mass_body_op.Set(Gf.Vec3d(0,0,-offset))
        spring_points=np.array([(-.18+.048*math.cos(t),.10+.048*math.sin(t),z-offset*(.84-z)/(.84-.63))
            for t,z in zip(np.linspace(0,2*math.pi*8,65),np.linspace(.63,.84,65))])
        update_mesh(self.spring,geo.tube(spring_points,.010,segments=12))
    def camera_view(self,view):
        self.set_state(self._display_state)
        if view=="decay_values":
            self.faces['decay_plot'].set_image(decay_panel(self._decay_records))
            return ([.25,-.68,.83],[.25,-.18,.83])
        if view=="overview": return ([1.45,-1.65,1.55],[-.05,.08,.92])
        if view=="decay_plot": return ([.25,-.68,.83],[.25,-.18,.83])
        if view=="response_plot": return ([.67,-.68,.83],[.67,-.18,.83])
        if view in self.faces: return self.faces[view].camera(origin=(0,0,.47))
        if view=="instruments": return ([.08,-2.25,1.15],[.08,0,.98])
        raise ValueError(f"unknown damped oscillator camera view: {view}")
__all__=["BENCH_ORIGIN","DampedOscillatorIdentificationBench"]
