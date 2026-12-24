"""Two-range movement, switchable shunts and independent reference-voltage circuit."""
from pathlib import Path
import tempfile
from PIL import Image, ImageDraw
from pxr import UsdGeom, UsdShade, Gf
from phybench.labkit import geometry as geo
from phybench.labkit.diagnosis_display import PrecisionFace as InstrumentFace
from phybench.labkit.textures import centered, font
from phybench.labkit.usd import place
from phybench.tasks.circuit.assets import CircuitBench, METER_FACE_Y, DIAL_CENTER_Z, METER_X
from phybench.tasks.circuit.textures import (DIAL_WIDTH_M, DIAL_HEIGHT_M, PX_PER_M,
    PIVOT_ABOVE_BOTTOM_M, SCALE_RADIUS_M, _polar)
from .model import nominal_shunt
from .wiring import NODES, WIRE_RADIUS, wire_paths


def deflection_angle(value):
    """-10 to 120 divisions fit on the face, including a faulty zero."""
    return -70 + (float(value)+10)/130*140


def dial_point(value):
    width, height = DIAL_WIDTH_M*PX_PER_M, DIAL_HEIGHT_M*PX_PER_M
    return _polar(width/2, height-PIVOT_ABOVE_BOTTOM_M*PX_PER_M,
                  SCALE_RADIUS_M*PX_PER_M, deflection_angle(value))


def make_dial(path):
    width, height = int(DIAL_WIDTH_M*PX_PER_M), int(DIAL_HEIGHT_M*PX_PER_M)
    image = Image.new('RGB',(width,height),(246,243,232))
    draw = ImageDraw.Draw(image)
    cx, cy = width/2, height-PIVOT_ABOVE_BOTTOM_M*PX_PER_M
    radius = SCALE_RADIUS_M*PX_PER_M
    ink = (24, 26, 30)
    for r in range(int(radius - 40), int(radius - 18)):
        draw.arc((cx-r,cy-r,cx+r,cy+r),200,340,fill=(176,186,196))
    draw.arc((cx-radius,cy-radius,cx+radius,cy+radius),200,340,fill=ink,width=2)
    for division in range(-10,121):
        angle = deflection_angle(division)
        major = division % 10 == 0
        draw.line([dial_point(division), _polar(cx,cy,radius+(34 if major else 16),angle)],
                  fill=(24,26,30),width=3 if major else 2)
        if major:
            centered(draw,_polar(cx,cy,radius+64,angle),str(division),font(30,bold=True),(24,26,30))
    # Keep the unit below the physical hub, not behind its projected disc.
    centered(draw,(cx,cy+56),'div',font(28,bold=True),ink)
    centered(draw,(cx,cy+88),'100 div = selected range',font(22),ink)
    draw.rounded_rectangle((4,4,width-5,height-5),radius=14,outline=ink,width=3)
    image.save(path)


class AmmeterBench(CircuitBench):
    needle_width = .00020

    def _materials(self):
        materials = super()._materials()
        # A backlit scale must not retain a cached shadow of the previous
        # pointer position when the movement changes between observations.
        shader = self.materials.shaders['AmmeterDial']
        sampler = UsdShade.Shader.Get(self.stage, str(materials['ammeter_dial'].GetPath()) + '/Texture')
        shader.GetInput('diffuseColor').DisconnectSource()
        shader.GetInput('diffuseColor').Set(Gf.Vec3f(0., 0., 0.))
        shader.GetInput('emissiveColor').ConnectToSource(sampler.ConnectableAPI(), 'rgb')
        shader.GetInput('roughness').Set(1.)
        return materials

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        supplied_directory = kwargs.get('texture_dir')
        directory = (Path(supplied_directory) if supplied_directory is not None else
                     Path(tempfile.gettempdir())/'phybench_ammeter_calibration_textures')
        directory.mkdir(parents=True,exist_ok=True)
        path = directory/'divisions_v4.png'
        if not path.exists():
            make_dial(path)
        self.texture_files['ammeter_dial'] = path

    def build(self):
        self.m=self._materials()
        self.build_environment()
        self.build_meter('ammeter')
        self._mesh('DeflectionReadback/Case',place(geo.rounded_box((.25,.055,.13),.006),.726,-.20,.12),self.m['meter_case'])
        from phybench.labkit.laboratory import mount_feet
        mount_feet(self, "DeflectionReadback", .726, -.20, .198, .033, .040, .055)
        self.readback=InstrumentFace(self,'DeflectionReadback',(.726,-.231,.12),.24,'DEFLECTION / div',('NO SAMPLE',),emissive=True)
        self._mesh('ReferenceMeter/Case',place(geo.rounded_box((.19,.075,.14),.008),-.17,.12,.11),self.m['meter_case'])
        self.reference=InstrumentFace(self,'ReferenceMeter',(-.17,.081,.131),.175,'REFERENCE VOLTAGE',['0.00000 V','Across 10.000 ohm'])
        self._mesh('Source/Case',place(geo.rounded_box((.20,.12,.11),.008),-.20,-.17,.095),self.m['meter_case'])
        self.source=InstrumentFace(self,'Source',(-.20,-.231,.10),.18,'DC SOURCE',['Disconnected','Request 0.0000 V'])
        self._mesh('ReferenceResistor/Body',place(geo.rounded_box((.105,.05,.03),.004),-.04,-.05,.055),self.m['ceramic'])
        self.build_switch()
        self._mesh('Shunts/Base',place(geo.rounded_box((.20,.07,.05),.005),.45,.12,.065),self.m['meter_case'])
        for name,x in [('low',.40),('high',.50)]:
            self._mesh('Shunts/'+name,place(geo.rounded_box((.06,.04,.016),.003),x,.12,.098),self.m['ceramic'])
        self._mesh('Shunts/DisplayHousing',place(geo.rounded_box((.20,.012,.10),.004),.45,.080,.09),self.m['meter_case'])
        self.shunts=InstrumentFace(self,'Shunts',(.45,.0735,.09),.19,'RANGE SELECTOR',[])
        selector=UsdGeom.Xform.Define(self.stage,self.bench_path+'/Shunts/Selector')
        self.selector=selector.AddTranslateOp()
        self._mesh('Shunts/Selector/Pointer',geo.rounded_box((.012,.012,.012),.002),self.m['red'])
        # Supply -> switch -> parallel movement/selected shunt -> reference -> supply.
        # Existing meter posts and switch contacts are reused. Other instruments
        # receive actual binding posts instead of wires ending inside their cases.
        for key in ('sp','sn','rp','rn','vp','vn','shp_low','shn_low','shp_high','shn_high'):
            x,y,z=NODES[key]
            color='red' if key in ('sp','rp','vp','shp_low','shp_high') else 'black'
            post=geo.lathe([(0,0),(.006,0),(.006,.012),(.004,.020),(0,.020)],segments=24)
            self._mesh('Terminals/'+key,place(post,x,y,z-.020),self.m[color])
        for name,(color,path) in wire_paths().items():
            self._mesh('Wires/'+name,geo.tube(path,WIRE_RADIUS,segments=12),self.m[color])
        self.build_lights()
        self.set_state({})
        return self

    def set_state(self,state):
        records={r['instrument']:r['value'] for r in state.get('instrument_records',[])}
        self.live.needles['ammeter'].Set(deflection_angle(records.get('deflection_div',0)))
        self.readback.set([f"{records['deflection_div']:.2f} div"] if 'deflection_div' in records else ['NO SAMPLE'])
        self.reference.set([f"{records.get('reference_v',0):.5f} V",'Across 10.000 ohm'])
        selected=state.get('range_name','low')
        labels=state.get('shunt_labels',{n:nominal_shunt(n) for n in ('low','high')})
        self.shunts.set([f"Selected: {selected} ({'0.1' if selected=='low' else '0.3'} A)",
                         f"Low label {labels['low']:.5f} ohm",f"High label {labels['high']:.5f} ohm"])
        self.selector.Set(Gf.Vec3d(.40 if selected=='low' else .50,.12,.112))
        for name in ('low','high'):
            UsdGeom.Imageable(self.stage.GetPrimAtPath(self.bench_path+'/Wires/ShuntSelect_'+name)).GetVisibilityAttr().Set(
                'inherited' if name==selected else 'invisible')
        self.source.set(['Connected' if state.get('switch_closed') else 'Disconnected',
                         f"Request {state.get('rheostat_fraction',0)*3:.4f} V"])
        self.set_switch(bool(state.get('switch_closed')))

    def camera_view(self,view):
        if view=='deflection_meter':return self.readback.camera()
        if view == 'ammeter':
            # Face-normal observation avoids systematic parallax between the
            # physical needle and the scale behind it. Keep the entire scale.
            x = METER_X['ammeter']
            return ([x, METER_FACE_Y - .172, DIAL_CENTER_Z + .47],
                    [x, METER_FACE_Y, DIAL_CENTER_Z + .47])
        if view=='reference_meter':
            eye, target = self.reference.camera()
            # The default face-normal eye lies INSIDE the DC source in front
            # of this meter. Clear its top with the entire display frustum,
            # including the lowest readout, rather than retrying a black view.
            eye[1] -= .08
            eye[2] += .12
            return eye, target
        if view=='shunts':
            eye, target = self.shunts.camera()
            # The face-normal eye intersects the deflection readback housing.
            # Lift the entire display frustum above that foreground instrument.
            eye[1] -= .08
            eye[2] += .22
            return eye, target
        if view=='overview':
            return [.65,-1.0,1.05],[.10,.03,.57]
        if view=='instruments':
            return ([.235,-1.53,1.27],[.235,-.025,.61])
        return super().camera_view(view)
