"""Non-inverting board, source, rails meter and two-channel scope."""
from __future__ import annotations
from phybench.labkit.electrical import cable, socket, instrument_details
from pathlib import Path
from PIL import Image,ImageDraw
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
from phybench.labkit.surface_textures import ensure_shell_textures, SHELL_TILE_METRES
from phybench.labkit.textures import font
from phybench.tasks.circuit.assets import CircuitBench

class ScopeFace(InstrumentFace):
    def set(self,lines):
        if not isinstance(lines,dict):
            return super().set(lines)
        signature=repr(lines)
        if signature==self.signature:
            return
        self.signature=signature
        from phybench.labkit.diagnosis_display import fitted_text
        from phybench.labkit.instrument_face import PAPER, INK, TEAL

        image=Image.new("RGB",(1536,960),PAPER)
        d=ImageDraw.Draw(image)
        d.rectangle((0,0,1535,97),fill=(217,236,240))
        d.rectangle((0,96,1535,101),fill=(10,118,128))
        d.text((30,14),"TWO CHANNEL SCOPE",font=font(54,bold=True),fill=TEAL)
        d.rectangle((20,140,800,910),fill=(17,41,57))
        for x in range(30,791,76):
            d.line((x,184,x,824),fill=(80,106,119),width=3)
        for y in range(184,825,80):
            d.line((30,y,790,y),fill=(80,106,119),width=3)
        wave=lines.get('waveform',{})
        for key,color,scale in [('input_v','yellow',.2),('output_v','cyan',2.)]:
            values=wave.get(key,[])
            if len(values)>1:
                points=[(30+i*760/(len(values)-1),max(184,min(824,504-v*80/scale))) for i,v in enumerate(values)]
                d.line(points,fill=color,width=5)
        for i,line in enumerate(lines.get('text',[])):
            fitted_text(d,line,(815,118+i*74,1516,182+i*74),52,bold=True,ink=INK)
        d.text((42,844),'CH1 0.2 V/div',font=font(41,bold=True),fill='yellow')
        d.text((428,844),'CH2 2 V/div',font=font(41,bold=True),fill='cyan')
        self._bind_image(image, signature)

class OpampDistortionDiagnosisBench(CircuitBench):
    def __init__(self, *args, texture_dir=None, texture_resolver=None, **kwargs):
        if texture_dir is not None:
            self.instrument_texture_dir = Path(texture_dir)
            self.instrument_texture_resolver = texture_resolver or str
        super().__init__(*args, texture_dir=texture_dir, texture_resolver=texture_resolver, **kwargs)
        self.texture_files.update(ensure_shell_textures(next(iter(self.texture_files.values())).parent))

    def build(self):
        self.m=self._materials(); self.build_environment(); self.faces={}
        shell = self.materials.plastic_shell('GeneratorShell', (0.16, 0.18, 0.20),
                    roughness=.46, clearcoat=.12,
                    roughness_texture='instrument_shell_roughness', wrap='repeat')
        for name,x,y,z,w,title in [('scope',-.25,.22,.19,.48,'SCOPE'),('generator',.28,.22,.17,.28,'SIGNAL SOURCE'),
                                 ('power_meter',.30,-.15,.12,.28,'SUPPLY VOLTMETER'),('circuit_board',-.70,0,.125,.30,'NONINVERTING G=11')]:
            self._mesh(name+'/Case',place(geo.rounded_box((w+.02,.08,w/2+.02),.008,corner_segments=8,
                       uv=name=='generator',uv_tile_size=SHELL_TILE_METRES),x,y,z),
                       shell if name=='generator' else self.m['meter_case'])
            instrument_details(self,name,(x,y,z),(w+.02,.08,w/2+.02))
            cls=ScopeFace if name=='scope' else InstrumentFace
            self.faces[name]=cls(self,name,(x,y-.045,z),w,title,[],emissive=True,image_theme="dark" if name=="scope" else "light")
        from phybench.labkit.precision_hardware import collar
        for name,x,z in (("Scope",-.25,.320),("Generator",.28,.250)):
            self._mesh(name+"/BncShoulder",place(collar(.005,.012,.004),
                       x,.22,z),self.m["steel"])
        # Actual teaching board: DIP package and feedback/input sockets with fixed probe wiring.
        self._mesh('Board/Base',place(geo.rounded_box((.32,.16,.015),.004),-.20,-.12,.055),self.m['ceramic'])
        self._mesh('Board/Opamp',place(geo.rounded_box((.04,.025,.012),.002),-.20,-.12,.070),self.m['black'])
        for i in range(4):
            for side in (-1,1):
                self._mesh(f"Board/Pin{i}_{'Left' if side < 0 else 'Right'}",place(geo.rounded_box((.003,.014,.002),.0004),-.215+i*.01,-.12+side*.018,.068),self.m['steel'])
        for name,x,y in [('Feedback',-.10,-.10),('GroundResistor',-.28,-.10)]:
            self._mesh('Board/'+name,place(geo.rounded_box((.05,.014,.012),.002),x,y,.07),self.m['ceramic'])
        self._mesh('Board/Support',place(geo.rounded_box((.30,.14,.0075),.001),-.20,-.12,.04375),self.m['black'])
        nodes={'input':(-.35,-.17,.075),'output':(-.18,-.17,.075),'ground':(-.30,-.18,.075),
               'generator':(.28,.22,.256),'scope':(-.25,.22,.326),'supply':(.30,-.15,.206)}
        for name,point in nodes.items():
            if name in ('input','output','ground'):
                self._mesh('SocketBases/'+name,place(geo.rounded_box((.012,.012,.0065),.001),point[0],point[1],.06575),self.m['black'])
            socket(self,'Sockets/'+name,point,self.m['black' if name=='ground' else 'red'])
        routes=[('Input','input','generator',[(-.39,-.17,.075),(-.44,-.28,.042),(.49,-.28,.042),(.49,.22,.042),(.49,.22,.256)]),
                ('Output','output','scope',[(-.18,-.23,.075),(-.525,-.23,.042),(-.525,.32,.042),(-.25,.32,.042),(-.25,.32,.326)]),
                ('Ground','ground','supply',[(-.30,-.24,.075),(-.30,-.32,.042),(.51,-.32,.042),(.51,-.15,.042),(.51,-.15,.206)])]
        for name,a,b,guides in routes:
            cable(self,'Wires/'+name,[nodes[a],*guides,nodes[b]],self.m['black' if name=='Ground' else 'red'],radius=.0015)
        self.build_lights(); self.set_state({}); return self

    def set_state(self,state):
        rows={r['instrument']:r for r in state.get('instrument_records',[])}
        def value(key,digits=3):
            return f"{rows[key]['value']:.{digits}f}" if key in rows else '--'
        f=state.get('frequency_hz',1000); a=state.get('amplitude_v',.02)
        scope_f=rows.get('output_fundamental_v',{}).get('frequency_hz',f)
        text=[f'f {scope_f:g} Hz',f'{1e6/scope_f/10:.2f} us/div',f"in {value('input_peak_v')} V",f"fund {value('output_fundamental_v')} V",
              f"max {value('output_max_v')} V",f"min {value('output_min_v')} V",f"slope {value('slope_v_per_us')}",
              f"phase {value('phase_deg',1)} deg",f"step SR {value('step_slew_v_per_us')} V/us",
              f"clip+ {value('positive_clip_v')} V",f"clip- {value('negative_clip_v')} V"]
        self.faces['scope'].set({'waveform':state.get('waveform',{}),'text':text})
        self.faces['generator'].set([f'{f:g} Hz',f'{a:.3f} V peak','SINE / High Z'])
        self.faces['power_meter'].set([f"+rail {value('positive_rail_v',2)} V",f"-rail {value('negative_rail_v',2)} V"])
        self.faces['circuit_board'].set(['POWER '+('ON' if state.get('power',True) else 'OFF'),'R1=1k R2=10k', 'replaced: '+(','.join(state.get('repairs',[])) or 'none')])

    def camera_view(self,view):
        if view=='generator':
            eye,target=self.faces[view].camera()
            eye[0]+=.45
            return eye,target
        if view in self.faces:
            return self.faces[view].camera()
        return ([.85,-1.15,1.20],[0,0,.62])
