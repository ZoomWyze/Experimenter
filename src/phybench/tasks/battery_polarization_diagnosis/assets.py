"""Cell fixture, contact module, electronic load, spare tray and pulse scope."""
from pxr import Gf, UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import author_mesh, place
from phybench.labkit.research_bench import ResearchBench
from phybench.labkit.electrical import cable, socket
from phybench.labkit.instrument_face import InstrumentFace
from .wiring import CELL_CENTER, SPARE_CELL_CENTER, TERMINALS, ROUTES, WIRE_RADIUS, wire_paths
BENCH_ORIGIN=(0.,0.,.47)

class BatteryPolarizationDiagnosisBench(ResearchBench):
    def build(self):
        self.foundation('PULSE VOLTAGE SAMPLES','LOAD TRANSIENT')
        self.box('Fixture/Base',(-.24,-.25,.065),(.30,.20,.05),self.case)
        self.moves={}
        self.cell_positions={'Cell':CELL_CENTER,'SpareCell':SPARE_CELL_CENTER}
        for name,position in self.cell_positions.items():
            xf=UsdGeom.Xform.Define(self.stage,f'{self.bench_path}/{name}')
            self.moves[name]=xf.AddTranslateOp();self.moves[name].Set(Gf.Vec3d(*position))
            body=place(geo.lathe([(0,-.055),(.028,-.055),(.028,.055),(0,.055)],segments=64),rotations=(('y',90),))
            author_mesh(self.stage,f'{self.bench_path}/{name}/Body',body,self.blue)
            for sign in (-1,1):
                cap=place(geo.lathe([(0,0),(.024,0),(.024,.002),(0,.002)],segments=48),sign*.055,0,0,rotations=(('y',90*sign),))
                author_mesh(self.stage,f'{self.bench_path}/{name}/Cap{sign+1}',cap,self.metal)
        # Two insulating saddles constrain the horizontal cell; metal end springs
        # carry current into supported binding posts rather than floating sockets.
        for x in (-.305,-.235):
            cradle=geo.lathe([(.028,-.006),(.032,-.006),(.032,.006),(.028,.006),(.028,-.006)],segments=64)
            self._mesh(f'Fixture/Saddle{int(x*1000)+400}',place(cradle,x,-.25,.118,rotations=(('y',90),)),self.case)
        for name,x in [('Positive',-.185),('Negative',-.355)]:
            self.box(f'Fixture/{name}Pedestal',(x,-.25,.100),(.030,.038,.020),self.ceramic)
            self.box(f'Fixture/{name}Spring',((x+(-.215 if name=='Positive' else -.325))/2,-.25,.118),
                     (abs(x-(-.215 if name=='Positive' else -.325)),.012,.006),self.metal)
        self.box('Load/Housing',(.13,-.16,.12),(.24,.23,.16),self.case)
        self.box('SpareTray',(.41,-.30,.055),(.24,.21,.03),self.ceramic)
        self.connector_positions={'Connector':(-.20,-.25,.118),'SpareConnector':(.47,-.30,.0825)}
        for name,position in self.connector_positions.items():
            xf=UsdGeom.Xform.Define(self.stage,f'{self.bench_path}/{name}')
            self.moves[name]=xf.AddTranslateOp();self.moves[name].Set(Gf.Vec3d(*position))
            author_mesh(self.stage,f'{self.bench_path}/{name}/Body',geo.rounded_box((.025,.025,.025),.002),self.ceramic)
        self.box('Fixture/ConnectorSeat',(-.20,-.25,.09775),(.026,.028,.0155),self.case)
        for i,(name,material) in enumerate((('Positive',self.red),('Negative',self.blue))):
            prefix=name.lower()
            socket(self,f'Fixture/Terminal{i}',TERMINALS[prefix+'_fixture'],material,
                   support_z=.110,support_material=self.metal)
            socket(self,f'Load/Terminal{i}',TERMINALS[prefix+'_load'],material,
                   support_z=.200,support_material=self.metal)
            # Strain-relief clips keep the short vertical section against the
            # instrument sides; the long slack section rests on the table.
            side=0. if i==0 else .27
            for j,z in enumerate((.075,.175)):
                self.box(f'Load/LeadClip{i}_{j}',(.005 if i==0 else .260,-.16,z),
                         (.022 if i==0 else .034,.014,.009),self.case)
            points=ROUTES[name]
            cable(self,f'Leads/{name}',points,material,radius=WIRE_RADIUS,centerline=wire_paths()[name])
        self.status=InstrumentFace(self,'LoadStatus',(.13,-.278,.13),.21,'LOAD / SERVICE',())
        self.set_state({});return self
    def set_state(self,state):
        events=state.get('events',[]);c=events[-1]['conditions'] if events else {}
        self.show_readings(state,'PULSE VOLTAGE SAMPLES',f"pre {c.get('conditioning_a',0):g}A/{c.get('conditioning_s',0):g}s rest {c.get('rest_s',0):g}s | {c.get('current_a',0):g}A/{c.get('duration_s',0):g}s")
        rows={r['instrument']:r['value'] for r in state.get('readings',[])};times=c.get('times_s',[])
        volts=[rows[f'voltage_{i}'] for i in range(len(times))] if times else []
        self.faces['plot'].set_plot(times,volts,x_label='test time (s)',y_label='voltage (V)',caption='Latest load sequence',tick_digits=5)
        replaced=state.get('replacement')
        self.status.set((f"{state.get('current_a',0):g} A",str(replaced or 'ORIGINAL').upper(), 'SERVICE USED' if replaced else 'SPARE READY'))
        for name,original in self.cell_positions.items():
            other='SpareCell' if name=='Cell' else 'Cell'
            target=self.cell_positions[other] if replaced=='cell' else original
            self.moves[name].Set(Gf.Vec3d(*target))
        for name,original in self.connector_positions.items():
            other='SpareConnector' if name=='Connector' else 'Connector'
            target=self.connector_positions[other] if replaced=='connector' else original
            self.moves[name].Set(Gf.Vec3d(*target))
