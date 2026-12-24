"""Task-owned Isaac scene: the titration bench as a pH-meter calibration station."""

from __future__ import annotations

from phybench.tasks.titration.isaac_scene import TitrationIsaacScene, relabelled_bench

RelabelledCalibrationBench = relabelled_bench(
    "ph_meter_fault",
    {
        "unknown": ("SAMPLE S", ["Unknown aqueous sample", "Measure as received", "Do not dilute"], (90, 96, 104)),
        "naoh": ("BUFFER  pH 7.00", ["Certified reference buffer", "pH 7.00 at 25 C", "Colour-coded yellow"], (200, 160, 20)),
        "phenolphthalein": ("pH 4.00", ["Certified buffer", "pH 4.00 at 25 C", "red"], (190, 40, 30)),
        "methyl_orange": ("pH 10.00", ["Certified buffer", "pH 10.00 at 25 C", "blue"], (30, 80, 190)),
        **{f'buffer_{value}':(f'pH {value}.00',['Certified reference buffer','25 C; use as received'],(40,100,150)) for value in (5,6,8,9)},
    },
)


class CalibrationBench(RelabelledCalibrationBench):
    def build_reagents(self):
        super().build_reagents()
        for name in ('NaOH','Unknown','Phenolphthalein','MethylOrange','BromothymolBlue','Pipette'):
            self.stage.RemovePrim(self.bench_path+'/Reagents/'+name)
        bottles=[('Buffer'+str(v),{4:'phenolphthalein',7:'naoh',10:'methyl_orange'}.get(v,'buffer_'+str(v))) for v in range(4,11)]+[('Sample','unknown')]
        for i,(name,label) in enumerate(bottles):
            self._bottle(name,-.44+i*.105,.30,body_r=.028,body_h=.085,neck_r=.012,
                         material=self.m['glass'],cap_material=self.m['cap_blue'],label=label)

        # Raise the entire set as one rigid group, including every label and cap.
        from pxr import UsdGeom, Gf
        group = UsdGeom.Xform.Define(self.stage,self.bench_path+"/Reagents")
        group.AddTranslateOp().Set(Gf.Vec3d(0,0,.254))
        wash = UsdGeom.Xform.Define(self.stage,self.bench_path+"/Reagents/WashBottle")
        wash.AddTranslateOp().Set(Gf.Vec3d(.907,-.01,0))

    def build(self):
        super().build()
        from pxr import UsdGeom
        from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
        # Keep hidden live handles valid for the shared state adapter, while
        # omitting unused titration apparatus from this calibration station.
        for name in ('Burette','Stand'):
            group = self.stage.GetPrimAtPath(self.bench_path+'/'+name)
            if not group.GetTypeName():
                group.SetTypeName('Xform')
            UsdGeom.Imageable(group).MakeInvisible()
        self.sample_card=InstrumentFace(self,'SampleCard',(-.19,-.05,.085),.15,'MEASUREMENT SAMPLE',['No sample'])
        self.precision_ph=InstrumentFace(self,'PrecisionPH',(.51,-.068,.14),.25,'CALIBRATION pH',('NO SAMPLE',),emissive=True)
        from phybench.labkit import geometry as geo
        from phybench.labkit.usd import place
        from phybench.labkit.laboratory import mount_feet
        mount_feet(self, "PrecisionPH", .51,-.038,.21,.032,.04,.065)
        self._mesh('PrecisionPH/Case',place(geo.rounded_box((.27,.05,.15),.006),.51,-.038,.14),self.m['meter_plastic'])
        self._mesh('SampleCard/Support',place(geo.rounded_box((.16,.015,.09),.003),-.19,-.041,.085),self.m['meter_plastic'])
        return self


class PhMeterFaultIsaacScene(TitrationIsaacScene):
    task_id = "ph_meter_fault"
    bench_class = CalibrationBench

    def sync(self,state):
        super().sync(state)
        self.bench.sample_card.set([str(state.get('solution','No sample')).replace('_',' '), 'Fresh aliquot; probe rinsed'])
        self.bench.precision_ph.set([f"{state['ph_display']:.2f} pH",str(state.get('solution',''))] if state.get('has_sample') else ['NO SAMPLE'])

    def camera_view(self,view):
        if view=='ph_meter':return self.bench.precision_ph.camera()
        return super().camera_view(view)


def create_scene(context):
    return PhMeterFaultIsaacScene(context)
