"""Task-specific distillation apparatus extending the established chemistry bench."""
from __future__ import annotations

from pxr import UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place, update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.titration.assets import TitrationBench


class BatchDistillationPrepBench(TitrationBench):
    def __init__(self, stage, root_path, **kwargs):
        if kwargs.get('texture_dir'):
            self.instrument_texture_dir = kwargs['texture_dir']
            self.instrument_texture_resolver = kwargs.get('texture_resolver') or str
        super().__init__(stage, root_path, **kwargs)

    def build(self):
        self.m = self._m()
        self.build_environment()
        UsdGeom.Imageable(self.stage.GetPrimAtPath(self.bench_path+'/Environment/LabRecord')).GetVisibilityAttr().Set('invisible')
        case = self.materials.preview("DistillationHousing", (.20, .24, .25), roughness=.45)
        from phybench.labkit.laboratory import mount_feet
        mount_feet(self, "Distillation/Mantle", -.26, .02, .14, .14, .04, .075)
        self._mesh("Distillation/Mantle", place(geo.rounded_box((.20, .20, .09), .018), -.26, .02, .12), case)
        self._mesh("Distillation/Flask", place(geo.lathe([(0,0),(.010,0),(.022,.018),(.034,.045),(.033,.052),(.010,.06),(0,.06)]), -.26,.02,.17), self.m["glass"])
        self.flask_liquid = self._mesh("Distillation/StillLiquid", place(geo.lathe([(0,0),(.022,0),(.022,.014),(0,.014)]),-.26,.02,.182),
            self.materials.liquid("StillLiquid", (.22,.52,.57), opacity=.44))
        self._mesh("Distillation/Head", geo.tube([(-.26,.02,.225),(-.26,.02,.34),(-.20,.02,.39),(-.08,.02,.39),(.02,.02,.32)],.009,segments=20), self.m["glass"])
        self._mesh("Distillation/CondenserBody", geo.tube([(-.08,.02,.39),(.03,.02,.39)],.021,segments=32), self.m['glass'])
        self._mesh("Distillation/CondenserInner", geo.tube([(-.08,.02,.39),(.03,.02,.39)],.006,segments=20), self.m["glass"])
        self._mesh("Distillation/CoolingIn", geo.tube([(-.055,.02,.365),(-.055,.065,.34)],.004,segments=12), self.m["stainless"])
        self._mesh("Distillation/CoolingOut", geo.tube([(.005,.02,.415),(.005,.065,.43)],.004,segments=12), self.m["stainless"])
        self._mesh("Distillation/Thermometer", geo.tube([(-.24,.02,.29),(-.24,.02,.44)],.004,segments=16), self.materials.preview("Thermometer",(.77,.79,.72),roughness=.5))
        # A low-form receiver leaves the numbered cuts visible behind it.
        receiver_x, height = .143, .070
        self._mesh('Distillation/Delivery',geo.tube([(.03,.02,.39),(receiver_x,.02,.31),(receiver_x,.02,.045+height+.008)],.006,segments=20),self.m['glass'])
        self._mesh('Distillation/ActiveReceiver',place(geo.lathe([(0,0),(.025,0),(.025,height),(.023,height),(.023,.003),(0,.003)]),receiver_x,.02,.045),self.m['glass'])
        for j,(x,y,r,h) in enumerate(((receiver_x,.02,.031,.005),(.75,.24,.045,.005),(-.26,.02,.044,.005))):
            z = .165 if j == 2 else .04
            self._mesh(f"Distillation/Pad{j}",place(geo.lathe([(0,0),(r,0),(r,h),(0,h)]),x,y,z),case)
        for label,size,center in (
            ("Tray",(.69,.09,.004),(.245,.28,.042)),
            ("Labels",(.69,.003,.032),(.245,.237,.060)),
            ("Console",(.85,.058,.119),(.43,-.205,.0995)),
            ("Post",(.016,.016,.35),(-.062,.114,.215)),
            ("Clamp",(.016,.087,.016),(-.062,.071,.39))):
            self._mesh("Distillation/"+label,place(geo.rounded_box(size,.002),*center),case)
        self.temperature_face = InstrumentFace(self,"Distillation/Temperature",(.12,-.236,.102),.19,"STILL HEAD / degC",["----"])
        self.receiver_face = InstrumentFace(self,"Distillation/Receiver",(.385,-.236,.102),.165,"RECEIVER / mL",["0.0"])
        self.refractometer_face = InstrumentFace(self,"Distillation/Refractometer",(.57,-.236,.102),.175,"REFRACTOMETER / RI",["----"])
        self.product_face = InstrumentFace(self,"Distillation/Product",(.75,-.236,.102),.16,"VOLUME / mL",["No volume record"])
        self._mesh('Distillation/ProductFlask', place(geo.lathe([(0,0),(.035,0),(.040,.06),(.030,.09),(.012,.12),(.012,.16),(.010,.16),(.010,.12),(.028,.09),(.038,.06),(.033,.003),(0,.003)]), .75,.24,.045), self.m['glass'])
        self.product_liquid = self._mesh('Distillation/ProductLiquid', place(geo.lathe([(0,0),(.025,0),(.025,.002),(0,.002)]),.75,.24,.05), self.materials.liquid('ProductLiquid',(.35,.65,.7),opacity=.45))
        self.receivers = []
        self.receiver_liquids = []
        for index in range(8):
            x = -.05 + index*.085
            mesh = self._mesh(f"Distillation/Receiver{index}", place(geo.lathe([(0,0),(.022,0),(.022,.072),(.018,.072),(.018,.003),(0,.003)]),x,.28,.044),self.m["glass"])
            label = InstrumentFace(self,f"Distillation/ReceiverLabel{index}",(x,.235,.06),.042,"CUT",[f"{index+1:02d}"])
            self.receivers.append(mesh)
            liquid = self._mesh(f'Distillation/CutLiquid{index}',place(geo.lathe([(0,0),(.017,0),(.017,.001),(0,.001)]),x,.28,.048),self.materials.liquid(f'CutLiquid{index}',(.30,.60,.66),opacity=.4))
            self.receiver_liquids.append(liquid)
        self.build_lights()
        self.set_state({})
        return self

    def set_state(self, state):
        rows = state.get("instrument_records", [])
        latest = {row["instrument"]: row for row in rows}
        temp = latest.get("temperature_c")
        ri = latest.get("refractive_index")
        receiver = latest.get("receiver_ml")
        self.temperature_face.set([f"{temp['value']:.1f} degC" if temp else "----"])
        self.receiver_face.set([f"Receiver {(receiver.get('fraction_id', 0) if receiver else 0)+1:02d}",f"{receiver['value']:.1f} mL" if receiver else "0.0 mL"])
        self.refractometer_face.set([f"{ri['value']:.4f} RI" if ri else "----",f"Sample {ri.get('sample_id','--')}" if ri else "Load sample"])
        # volume_ml identifies an operation record, not the remaining batch.
        # In particular a 0.2 mL aliquot must not display the product balance.
        volume = latest.get('volume_ml')
        if volume:
            operation = volume.get('operation')
            label = {'sample': 'Sample aliquot', 'transfer': 'Transfer dose',
                     'mixed_product': 'Mixed batch'}.get(operation, 'Recorded volume')
            self.product_face.set([label, f"{volume['value']:.1f} mL",
                                   f"{label}"])
        else:
            self.product_face.set(['No volume record'])
        fractions = {f['id']: f['volume'] for f in state.get('fractions', [])}
        for index, liquid in enumerate(self.receiver_liquids):
            height = max(.0001, .065 * min(14., fractions.get(index, 0.)) / 14.)
            update_mesh(liquid,place(geo.lathe([(0,0),(.017,0),(.017,height),(0,height)]),-.05+index*.085,.28,.048))
        height = max(.0001, .10 * min(100.,state.get('product_volume_ml',0.)) / 100.)
        update_mesh(self.product_liquid,place(geo.lathe([(0,0),(.025,0),(.025,height),(0,height)]),.75,.24,.05))
        liquid_volume = max(0., min(100., float(state.get("still_volume_ml",100))))
        update_mesh(self.flask_liquid, place(geo.lathe([(0,0),(.021,0),(.021,.014*liquid_volume/100.),(0,.014*liquid_volume/100.)]),-.26,.02,.182))

    def camera_view(self, view):
        if view == "temperature": return self.temperature_face.camera()
        if view == "refractometer": return self.refractometer_face.camera()
        if view == "receivers": return self.receiver_face.camera()
        if view == "product": return self.product_face.camera()
        if view == "still": return ([-.20,-.40,.78],[-.15,.03,.68])
        return ([1.10,-1.55,1.35],[.20,.10,.66])


BatchDistillationBench = BatchDistillationPrepBench
