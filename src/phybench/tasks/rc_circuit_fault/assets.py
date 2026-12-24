"""RC component board and independent meters on the existing electrical bench."""
from __future__ import annotations
from phybench.labkit.electrical import cable, socket, rounded_route, sample_path
from pxr import UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
from phybench.tasks.circuit.assets import CircuitBench


def wire_visibility(state):
    """The selected resistor is grounded during discharge and open in isolation."""
    reference = state.get('selection', 'device') == 'reference'
    mode = state.get('mode', 'isolated')
    return {
        'Feed': not reference and mode == 'charge',
        'Node': not reference and mode in ('charge', 'discharge'),
        'ReferenceFeed': reference and mode == 'charge',
        'ReferenceNode': reference and mode in ('charge', 'discharge'),
        'Discharge': not reference and mode == 'discharge',
        'ReferenceDischarge': reference and mode == 'discharge',
    }


def instrument_lines(state):
    rows={r['instrument']:r for r in state.get('instrument_records',[])}
    def value(name,digits):
        return f"{rows[name]['value']:.{digits}f}" if name in rows else '----'
    resistance=rows.get('resistance_ohm',{})
    return {'voltmeter':[f"C {value('capacitor_v',3)} V",f"Supply {value('supply_v',3)} V",
                         f"Time {value('elapsed_s',1)} s"],
            'resistance':[f"{value('resistance_ohm',0)} ohm",resistance.get('selection','Isolated')],
            'circuit':[state.get('mode','isolated'),state.get('selection','device'),
                       f"C label 1000 uF"]}


class RcCircuitFaultBench(CircuitBench):
    def build(self):
        self.m=self._materials()
        self.build_environment()
        case=self.m['meter_case']
        self._mesh('VoltageMeter/Case',place(geo.rounded_box((.28,.10,.20),.009,corner_segments=8),-.22,.12,.14),case)
        self.voltmeter=InstrumentFace(self,'VoltageMeter',(-.22,.069,.15),.26,'10 Mohm VOLTMETER',[],emissive=True)
        self._mesh('Ohmmeter/Case',place(geo.rounded_box((.24,.10,.14),.008,corner_segments=8),.20,.12,.168),case)
        self._mesh("Ohmmeter/Plinth",place(geo.rounded_box((.21,.09,.058),.004),.20,.12,.069),case)
        self.ohmmeter=InstrumentFace(self,'Ohmmeter',(.20,.069,.178),.22,'ISOLATED OHMMETER',[],emissive=True)
        self._mesh('Board/Base',place(geo.rounded_box((.47,.20,.025),.006),0,-.15,.0525),self.m['ceramic'])
        for name,x in [('Device',-.13),('Reference',.02)]:
            self._mesh('Board/'+name+'Resistor',place(geo.rounded_box((.09,.035,.025),.004),x,-.12,.080),self.m['ceramic'])
        self._mesh('Board/Capacitor',place(geo.lathe([(0,0),(.025,0),(.025,.075),(0,.075)]),.15,-.12,.065),case)
        self._mesh('Board/CapacitorTop',place(geo.lathe([(0,0),(.024,0),(.024,.002),(0,.002)]),.15,-.12,.14),self.m['steel'])
        self._mesh('Controls/Case',place(geo.rounded_box((.25,.08,.14),.008,corner_segments=8),.51,-.13,.11),case)
        self.controls=InstrumentFace(self,'Controls',(.51,-.171,.12),.23,'CHARGE / DISCHARGE',[],emissive=True)
        # Every connector has an explicit physical seat. Resistor terminals sit
        # on board-mounted insulating posts, not in the gap beside the body.
        nodes={'source':(-.32,-.25,.116),'r_in':(-.18,-.12,.103),
               'r_out':(-.08,-.12,.103),'ref_in':(-.03,-.12,.103),
               'ref_out':(.07,-.12,.103),'c_plus':(.135,-.12,.148),
               'c_minus':(.165,-.12,.148),'ground':(-.26,-.25,.116),
               'meter_plus':(-.27,.12,.246),'meter_minus':(-.17,.12,.246)}
        for name,point in nodes.items():
            support=(.11 if name in ('source','ground') else .142 if name.startswith('c_')
                     else .24 if name.startswith('meter_') else .065)
            socket(self,'Sockets/'+name,point,
                   self.m['black'] if name in ('ground','c_minus','meter_minus') else self.m['red'],
                   support_z=support,support_material=self.m['black'])
        for name,x in [('Device',-.13),('Reference',.02)]:
            self._mesh('Board/'+name+'Seat',place(geo.rounded_box((.075,.025,.0025),.0005),
                       x,-.12,.06625),self.m['black'])
        connections=[('Feed','source','r_in','red'),('Node','r_out','c_plus','red'),
                ('ReferenceFeed','source','ref_in','red'),('ReferenceNode','ref_out','c_plus','red'),
                ('Discharge','ground','r_in','black'),('ReferenceDischarge','ground','ref_in','black'),
                ('Return','c_minus','ground','black'),('ProbePlus','c_plus','meter_plus','red'),
                ('ProbeMinus','c_minus','meter_minus','black')]
        # Dedicated front lanes and connector fan-outs avoid crossings;
        # the regression check evaluates only simultaneously connected wires.
        uses={name:0 for name in nodes}
        for index,(name,a,b,color) in enumerate(connections):
            p,q=nodes[a],nodes[b]
            lane=-.32-.014*index
            def escape(node):
                point=nodes[node]
                count=uses[node]; uses[node]+=1
                offset=(count-1)*.012
                x=point[0]+offset
                # Insert vertically, then fan out immediately above the socket.
                z=point[2]+.022
                return [(point[0],point[1],point[2]+.005),
                        (x,point[1]-.024,z),(x+.080 if node=="ground" else x,-.29,z),
                        (x+.080 if node=="ground" else x,lane,.042)]
            first=escape(a)
            if name.startswith('Probe'):
                edge=-.40 if name=='ProbePlus' else -.44
                rear=.23 if name=='ProbePlus' else .26
                route=[p,*first,(edge,lane,.042),(edge,rear,.042),
                       (edge,rear,.268),(q[0],rear,.268),(q[0],q[1],.268),q]
            else:
                last=escape(b)
                route=[p,*first,last[-1],*last[-2::-1],q]
            path=sample_path(rounded_route(route),step=.001)
            cable(self,'Wires/'+name,route,self.m[color],centerline=path)
        self._mesh('Source/Case',place(geo.rounded_box((.14,.09,.07),.005),-.29,-.25,.075),case)
        InstrumentFace(self,'Source',(-.29,-.296,.08),.13,'DC SUPPLY',['1 - 5 V'])
        self.build_lights()
        self.set_state({})
        return self

    def set_state(self,state):
        lines=instrument_lines(state)
        self.voltmeter.set(lines['voltmeter'])
        self.ohmmeter.set(lines['resistance'])
        self.controls.set(lines['circuit'])
        for name,active in wire_visibility(state).items():
            UsdGeom.Imageable(self.stage.GetPrimAtPath(self.bench_path+'/Wires/'+name)).GetVisibilityAttr().Set('inherited' if active else 'invisible')

    def camera_view(self,view):
        if view=='voltmeter':
            return self.voltmeter.camera()
        if view=='resistance_meter':
            # Elevated line of sight clears the capacitor in front of this meter.
            return ([.20,-.30,.81],[.20,.069,.648])
        if view=='circuit':
            # Include both resistors, the capacitor and the switching display.
            return ([.20,-1.29,1.17],[.135,-.14,.57])
        return ([.29,-1.29,1.16],[.075,-.07,.60])
