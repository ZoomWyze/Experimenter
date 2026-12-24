"""Titration furniture reused for a thermostated conductivity station (metres)."""
from pxr import UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.titration.isaac_scene import relabelled_bench

Base = relabelled_bench('conductometric_kinetics',{
    'unknown':('ESTER STOCK',['Nominal 0.0500 mol/L','Fresh aliquots'],(50,100,150)),
    'naoh':('HYDROXIDE STOCK',['0.0500 mol/L','Keep capped'],(70,90,160)),
    'water':('CONDUCTIVITY STANDARD',['1.410 mS/cm at 25 C','Certified reference'],(60,130,90))})


class ConductometricKineticsBench(Base):
    def build(self):
        super().build()
        for name in ('Burette','Stand','PhMeter','Electrode','Reagents/Phenolphthalein','Reagents/MethylOrange','Reagents/BromothymolBlue'):
            prim = self.stage.GetPrimAtPath(self.bench_path+'/'+name)
            if prim:
                if not prim.GetTypeName():
                    prim.SetTypeName('Xform')
                UsdGeom.Imageable(prim).MakeInvisible()
        material = self.materials.preview('ThermostatBlue',(.07,.20,.27),roughness=.45)
        metal = self.materials.preview('CellPlatinum',(.65,.68,.70),metallic=.9,roughness=.25)
        self._mesh('Thermostat/Case',place(geo.rounded_box((.22,.17,.045),.005),0,.055,.065),material)
        for i,x in enumerate((-.008,.008)):
            self._mesh(f'ConductivityProbe/Electrode{i}',place(geo.lathe([(0,0),(.002,0),(.002,.09),(0,.09)]),x,.055,.112),metal)
        self._mesh('ConductivityProbe/Crossbar',place(geo.rounded_box((.045,.012,.012),.002),0,.055,.202),material)
        from phybench.labkit.electrical import rounded_route
        self._mesh("Dispenser/Housing",place(geo.rounded_box((.245,.066,.13),.005),0,.234,.36),material)
        self._mesh("ConductivityProbe/Bracket",geo.tube(
            [(0,.055,.202),(0,.14,.202),(0,.14,.075)],.005),metal)
        signal=[(0,.055,.206),(0,.055,.265),(.145,.055,.24),(.21,.145,.24),(.21,.23,.29)]
        self._mesh("Meter/Lead",geo.tube(rounded_route(signal,.035),.003),material)
        for name,x in [('Meter',.28),('Thermometer',-.269)]:
            self._mesh(name+'/Foot',place(geo.rounded_box((.14,.060,.016),.003),x,.23,.048),material)
            self._mesh(name+'/Post',place(geo.rounded_box((.022,.022,.234),.003),x,.23,.173),metal)
            self._mesh(name+'/Case',place(geo.rounded_box((.23,.06,.14),.005),x,.23,.36),material)
        self.meter = InstrumentFace(self,'Meter',(.28,.195,.36),.22,'CONDUCTIVITY',('NO SAMPLE',))
        self.thermometer = InstrumentFace(self,'Thermometer',(-.269,.195,.36),.22,'BATH TEMPERATURE',('NO SAMPLE',))
        self.dispenser = InstrumentFace(self,'Dispenser',(.0,.195,.36),.23,'DISPENSED VOLUMES',('NO MIXTURE',))
        self.set_records({})
        return self

    def set_records(self,state):
        rows = {r['instrument']:r for r in state.get('instrument_records',[])}
        c,t = rows.get('conductivity'),rows.get('time')
        self.meter.set(([f"{c['value']:.2f} mS/cm",f"id {c['reading_id']}",
            f"{t['value']:.0f} s  id {t['reading_id']}" if t else 'STANDARD'] if c else ['NO SAMPLE']))
        temp = rows.get('temperature')
        self.thermometer.set([f"{temp['value']:.1f} degC",f"id {temp['reading_id']}"] if temp else ['NO SAMPLE'])
        mixture = state.get('mixture')
        self.dispenser.set([f'Ester {mixture[0]:.1f} mL',f'Base {mixture[1]:.1f} mL'] if mixture else ['NO MIXTURE'])
        if mixture:
            self.set_solution(mixture[0]+mixture[1],(.94,.98,1.),0.)
        else:
            self.set_solution(0.,(.94,.98,1.),0.)

    def camera_view(self,view):
        faces = dict(conductivity_meter='meter',thermometer='thermometer',dispenser='dispenser')
        if view in faces:
            return getattr(self,faces[view]).camera()
        return ([.22,-1.20,1.10], [0.,-.04,.63])
