"""Task-specific physical geometry. Only acquired display records drive screens."""
from phybench.labkit.electrical import cable, socket
import os,math
from pathlib import Path
from pxr import UsdLux,Gf,Sdf
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place,update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.circuit.assets import CircuitBench
BENCH_ORIGIN=(0.,0.,.47)
class HallTransportIdentificationBench(CircuitBench):
    def __init__(self,*args,texture_dir=None,texture_resolver=None,**kwargs):
        super().__init__(*args,texture_dir=texture_dir,texture_resolver=texture_resolver,**kwargs)
        self.instrument_texture_dir=Path(texture_dir) if texture_dir else Path(os.environ.get('PHYBENCH_STUDIO_CAPTURE_ROOT','/tmp'))/'instrument-textures'/'hall_transport_identification'
        self.instrument_texture_resolver=texture_resolver or str
    def box(self,name,center,size,mat):
        housing = name.endswith('/Case') or name in ('Supply/Body','Fluxmeter/Body','Workstation/Body','VoltageSupply/Body','LightSource/Body')
        radius = min(.008, min(size)/4) if housing else min(size)/10
        return self._mesh(name,place(geo.rounded_box(size,radius,corner_segments=8 if housing else 5),*center),mat)
    def build(self):
        self.m=self._materials();self.faces={}
        self.build_environment()
        for name,x,title in [('instruments',-.43,'HALL TRANSPORT'),('transport_plot',.43,'ACQUIRED TRANSVERSE SIGNAL')]:
            self.box(name+'/Case',(x,.18,.47),(.72,.14,.39),self.m['meter_case'])
            self.box(name+'/Stand',(x,.22,.16),(.04,.04,.24),self.m['steel'])
            self.box(name+'/Foot',(x,.21,.055),(.32,.22,.03),self.materials.rubber_foot('InstrumentRubberFoot'))
            self.faces[name]=InstrumentFace(self,name,(x,.105,.47),.56,title,('NO ACQUISITION',),emissive=True)
        # Outer end panels are part of the rack and leave the optical area clear.
        for j, (x, side) in enumerate(((-.43,-1),(.43,1))):
            self.box(f"Rail/Plate{j}",(x+side*.318,.107,.47),(.054,.009,.302),self.m["steel"])
            ribs = [place(geo.rounded_box((.033,.002,.003),.0007),
                          x+side*.318,.102,.47+.009*i) for i in range(-9,10)]
            self._mesh(f"Rail/Louvers{j}",geo.merge(*ribs),self.m["black"])
        self.box('Magnet/Base',(0,-.24,.075),(.42,.28,.07),self.m['black'])
        for name,x in [('Left',-.17),('Right',.17)]:self.box('Magnet/Yoke'+name,(x,-.24,.22),(.065,.22,.28),self.m['steel'])
        # Return yokes, flanged bobbins and exposed windings around the pole pieces.
        copper = self.materials.preview("Winding", (.60,.176,.048), metallic=.62, roughness=.30)
        ink = self.materials.preview("Bakelite", (.024,.035,.043), roughness=.43)
        for j, (z, sign) in enumerate(((.14, 1), (.35, -1))):
            back = z - sign*.031
            self.box(f"Magnet/Crossbar{j}", (0,-.24,back), (.275,.18,.040), self.m['steel'])
            pole = geo.lathe([(0,-.011),(.041,-.011),(.041,.049),(.033,.063),
                              (.032,.064),(0,.064)], segments=64)
            self._mesh(f"Magnet/Pole{j}", place(pole,0,-.24,z,
                       rotations=(("x",180 if sign<0 else 0),)), self.m['steel'])
            centre = z + sign*.016
            flange = geo.lathe([(.041,-.003),(.081,-.003),(.082,-.002),
                                (.082,.002),(.081,.003),(.041,.003)], closed_profile=True)
            for side in (-1,1):
                self._mesh(f"Magnet/Bobbin{j}_{int(side>0)}",
                           place(flange,0,-.24,centre+side*.024),ink)
            profile = [(.042,-.021),(.074,-.021)]
            for t in range(14):
                a = -.021+t*.003
                profile.extend([(.076,a+.0006),(.076,a+.0024),(.074,a+.003)])
            profile.append((.042,.021))
            self._mesh(f"Magnet/Coil{j}",place(geo.lathe(profile,closed_profile=True,
                       segments=80),0,-.24,centre),copper)
        # The insulating carrier is supported from the left return post.
        self.box("Sample/Slide",(-.09125,-.24,.244),(.0925,.045,.008),ink)
        self.box("Sample/Rail",(-.074,-.24,.238),(.127,.023,.004),self.m["steel"])
        self.box('Sample/Holder',(0,-.24,.244),(.09,.065,.004),self.m['ceramic'])
        self.box('Sample/HallBar',(0,-.24,.24625),(.012,.004,.0005),self.m['black'])
        self.box("Breakout/Body",(.48,-.24,.073),(.18,.13,.066),self.m["meter_case"])
        contacts=[(-.006,0),(.006,0),(-.002,-.002),(.002,-.002),(0,.002),(0,-.002)]
        for j,(x,y) in enumerate(contacts):
            self.box('Sample/Contact'+str(j),(x,-.24+y,.2466),(.0008,.0008,.0002),self.m['brass'])
            material=self.m['red'] if j%2 else self.m['black']
            end=(.42+j*.024,-.24,.112)
            socket(self,'Breakout/Socket'+str(j),end,material,radius=.003)
            cable(self,'Leads/Wire'+str(j),[(x,-.24+y,.2467),
                  (x*5,-.36-j*.005,.253),(.25+j*.015,-.40-j*.005,.043),
                  (end[0],-.40-j*.005,.043),(end[0],-.33,.12),end],material,radius=.00035)
            # Paired pass-through terminals share a net inside the breakout.
            net=('IPlus','IMinus','VxPlus','VxMinus','VyPlus','VyMinus')[j]
            incoming=self.stage.GetPrimAtPath(self.bench_path+'/Breakout/Socket'+str(j))
            incoming.CreateAttribute('electrical:net',Sdf.ValueTypeNames.String).Set(net)
            output=(end[0],-.205,.112)
            internal=cable(self,'Breakout/Internal'+net,
                [(end[0],end[1],.106),(end[0],end[1],.098),
                 (output[0],output[1],.098),(output[0],output[1],.106)],
                self.m['copper'],radius=.0006)
            internal.GetPrim().CreateAttribute('electrical:internal',Sdf.ValueTypeNames.Bool).Set(True)
            internal.GetPrim().CreateAttribute('electrical:net',Sdf.ValueTypeNames.String).Set(net)
            instrument=(-.68+j*.10,.18,.671)
            for label,point,support in (('Output',output,.106),('Instrument',instrument,.665)):
                mesh=socket(self,'Harness/'+label+net,point,material,radius=.003,support_z=support)
                mesh.GetPrim().CreateAttribute('electrical:net',Sdf.ValueTypeNames.String).Set(net)
            rear=.37+j*.012
            cable(self,'Harness/Lead'+net,[output,(output[0],-.15,.126),
                  (.63+j*.012,-.15,.126),(.63+j*.012,-.08,.043),
                  (.63+j*.012,rear,.043),(instrument[0],rear,.043),
                  (instrument[0],rear,.54),(instrument[0],.29,.69),
                  (instrument[0],.18,.69),instrument],material,radius=.0009)
        # The second instrument receives the acquired trace through a separate
        # data link, rather than putting a display in the sample current circuit.
        for label,point in (('Measurement',(-.10,.22,.671)),('Plot',(.10,.22,.671))):
            socket(self,'DataLink/'+label,point,self.m['black'],radius=.004,support_z=.665)
        cable(self,'DataLink/Cable',[(-.10,.22,.671),(-.10,.29,.69),
              (.10,.29,.69),(.10,.22,.671)],self.m['black'],radius=.0015)
        self.build_lights()

        self.set_state({});return self
    def set_state(self,state):
        self._state=state;rows=state.get('displayed',[]);events=state.get('events',[]);byid={r['reading_id']:r for r in rows}
        vals={r['instrument']:r['value'] for r in rows}
        if vals:
            self.faces['instruments'].set((f"B {vals['field_t']:+.3f} T   I {vals['current_ma']:+.3f} mA",f"Vx {vals['longitudinal_mv']:+.3f} mV",f"Vy {vals['transverse_mv']:+.3f} mV"))
        else:self.faces['instruments'].set(('NO ACQUISITION','0.001 T / mA / mV'))
        points=[]
        for e in events:
            v={byid[k]['instrument']:byid[k]['value'] for k in e['reading_ids']};points.append((v['field_t'],v['transverse_mv']))
        self.faces['transport_plot'].set_plot([x for x,y in points],[y for x,y in points],x_label='B (T)',y_label='Vy (mV)',caption='Raw samples; varying I',connect=False)

    def camera_view(self,view):
        if view in self.faces:
            eye, target = self.faces[view].camera()
            eye[2] += .175
            return eye, target
        if view=='sample_contacts':return ([.008,-.285,.745],[0,-.24,.7165])
        if view=='overview':return ([1.20,-1.9,1.45],[0,0,.74])
        if view=='instruments':return ([.05,-1.42,1.05],[0,.12,.67])

        raise ValueError('unknown instrument view')
