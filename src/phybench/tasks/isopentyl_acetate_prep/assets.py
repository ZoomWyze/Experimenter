"""Supported reaction/workup apparatus on the shared metre-scale fluid bench."""
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place, update_mesh
from phybench.labkit.instrument_face import InstrumentFace
from phybench.tasks.coupled_assay_diagnosis.assets import CoupledAssayDiagnosisBench as Base
from .display import analyzer_image, latest_lines

TEXTURE_VERSION = 2
BENCH_ORIGIN = (0.,0.,.47)

class IsopentylAcetatePrepBench(Base):
    face_specs = (('analysis',-.46,'SAMPLE ANALYZER'),('balance',0.,'NET LIQUID MASS'),
                  ('fractions',.46,'FRACTION HEAD'))

    def __init__(self,*args,**kw):
        super().__init__(*args,**kw)
        if kw.get('texture_dir') is None:
            self.instrument_texture_dir = self.instrument_texture_dir.parent/'isopentyl-acetate-v2'

    def vessel(self,name,x,y,z,radius,height,material):
        profile = [(0,0),(radius,0),(radius,height),(radius-.002,height),(radius-.002,.003),(0,.003)]
        return self._mesh(name,place(geo.lathe(profile,segments=48),x,y,z),material)

    def liquid(self,name,x,y,z,radius,height):
        return self.cylinder(name,(x,y,z+height/2),radius,height,self.water)

    @staticmethod
    def receiver_position(index):
        row, column = divmod(index, 4)
        return .30 + column*.095, -.30 + row*.075, .07 + row*.021

    def build_apparatus(self):
        # All bases contact the tabletop at local z=.04; clamps contact the condenser.
        self.box('Reaction/Mantle',(-.56,-.14,.09),(.20,.19,.10),self.blue)
        self._mesh('Reaction/Flask',place(geo.lathe([(0,0),(.025,0),(.042,.015),(.045,.045),(.037,.075),(.012,.10),(.012,.13),(.010,.13),(.010,.10),(.035,.074),(.043,.045),(.040,.017),(.024,.003),(0,.003)],segments=48),-.56,-.14,.14),self.glass)
        self.flask_liquid = self.liquid('Reaction/Liquid',-.56,-.14,.164,.034,.025)
        self.cylinder('Reaction/Neck',(-.56,-.14,.27),.012,.06,self.glass)
        self.cylinder('Reaction/Condenser',(-.56,-.14,.365),.022,.13,self.glass)
        self.cylinder('Reaction/InnerTube',(-.56,-.14,.365),.007,.13,self.white)
        self.box('Reaction/StandFoot',(-.68,-.13,.05),(.09,.23,.02),self.steel)
        self.cylinder('Reaction/Stand',(-.68,-.13,.285),.006,.45,self.steel)
        self.box('Reaction/Clamp',(-.62,-.13,.39),(.12,.02,.018),self.steel)
        # Water enters the bottom of the jacket and leaves the top; both
        # connections terminate at the recirculator, never in open tabletop space.
        self.box('Cooling/Recirculator',(-.60,.075,.11),(.22,.15,.14),self.blue)
        for j,z in enumerate((.32,.41)):
            self._mesh('Reaction/CoolingPort'+str(j),geo.tube([(-.56,-.12,z),(-.56,-.085,z)],.005),self.glass)
            self._mesh('Reaction/CoolingHose'+str(j),geo.tube([(-.56,-.085,z),(-.66+j*.04,-.02,z),(-.66+j*.04,.075,.18)],.004),self.blue)
        self.status = InstrumentFace(self,'Reaction/Status',(-.48,-.27,.16),.17,'THERMOSTAT',('80.0 C','STILL OFF'))
        self.box('Separation/Foot',(-.14,-.15,.05),(.19,.22,.02),self.steel)
        self.cylinder('Separation/Stand',(-.22,-.13,.245),.006,.39,self.steel)
        self.box('Separation/Clamp',(-.15,-.13,.35),(.14,.018,.016),self.steel)
        outer = [(0,0),(.012,0),(.012,.04),(.055,.12),(.055,.15),(.02,.20),(.02,.24),(.018,.24),(.018,.20),(.052,.15),(.052,.12),(.010,.04),(0,0)]
        self._mesh('Separation/Funnel',place(geo.lathe(outer,segments=48),-.08,-.14,.12),self.glass)
        # Adjacent layers share one interface and follow the conical vessel wall.
        self.upper = self._mesh('Separation/Upper',place(geo.lathe([(0,0),(.047,0),(.052,.01),(.052,.027),(0,.027)],segments=48),-.08,-.14,.23),self.water)
        aqueous = self.materials.preview('AqueousPhase',(.22,.58,.65),roughness=.3)
        self.lower = self._mesh('Separation/Lower',place(geo.lathe([(0,0),(.010,0),(.047,.07),(0,.07)],segments=48),-.08,-.14,.16),aqueous)
        self.box('Separation/Stopcock',(-.08,-.14,.145),(.06,.014,.014),self.blue)
        self.cylinder('Separation/Stopper',(-.08,-.14,.37),.021,.02,self.white)
        self.vessel('Separation/WasteBeaker',-.08,-.14,.04,.035,.06,self.glass)
        self.box('Balance/Body',(.12,-.34,.065),(.18,.15,.05),self.blue)
        self.cylinder('Balance/Pan',(.12,-.34,.10),.055,.02,self.steel)
        self.vessel('Balance/Product',.12,-.34,.11,.025,.075,self.glass)
        self.product_liquid = self.liquid('Balance/ProductLiquid',.12,-.34,.114,.021,.001)
        self.box('Drying/Rack',(.18,-.12,.055),(.16,.15,.03),self.blue)
        self.vessel('Drying/Flask',.18,-.12,.07,.032,.095,self.glass)
        self.cylinder('Drying/Granules',(.18,-.12,.077),.027,.008,self.white)
        self.box('Receivers/Rack',(.45,-.1875,.055),(.37,.30,.03),self.blue)
        for row in range(1,4):
            _, y, z = self.receiver_position(row*4)
            self.box(f'Receivers/Tier{row}',(.45,y,(z+.07)/2),(.37,.075,z-.07),self.blue)
        self.receiver_liquids = []
        for j in range(16):
            x,y,z = self.receiver_position(j)
            self.vessel('Receivers/Flask'+str(j),x,y,z,.026,.075,self.glass)
            self.receiver_liquids.append(self.liquid('Receivers/Liquid'+str(j),x,y,z+.004,.022,.001))
            InstrumentFace(self,'Receivers/Label'+str(j),(x,y-.029,z+.063),.045,'CUT',(str(j+1),))
        # Separate distillation configuration: head sidearm, descending Liebig
        # condenser, vented receiving adapter. Reflux has an open top instead.
        self._mesh('Distillation/TransferTube',geo.tube([(-.56,-.14,.29),(-.44,-.14,.29),(.224,-.14,.236),(.224,-.30,.157),(.30,-.30,.153),(.30,-.30,.13)],.006),self.glass)
        self._mesh('Distillation/CondenserJacket',geo.tube([(-.38,-.14,.285),(.19,-.14,.239)],.015),self.glass)
        self.cylinder('Distillation/Thermometer',(-.56,-.14,.335),.003,.12,self.steel)
        self._mesh('Distillation/Vent',geo.tube([(.224,-.23,.192),(.20,-.23,.22)],.003),self.glass)
        for j,(x,z) in enumerate(((.16,.242),(-.35,.283))):
            self._mesh('Distillation/WaterPort'+str(j),geo.tube([(x,-.14,z),(x,-.105,z)],.005),self.glass)
            self._mesh('Distillation/WaterHose'+str(j),geo.tube([(x,-.105,z),(x,.02,z),(-.56+j*.04,.075,.18)],.004),self.blue)
        self.box('Distillation/SupportFoot',(.69,-.12,.05),(.095,.22,.02),self.steel)
        self.cylinder('Distillation/Support',(.69,-.12,.21),.006,.30,self.steel)
        self.box('Distillation/SupportArm',(.42,-.12,.238),(.54,.018,.018),self.steel)
        self._mesh('Distillation/Clamp',geo.tube([(.16,-.12,.238),(.16,-.14,.238)],.009),self.steel)

    def set_state(self,state):
        self.faces['analysis'].set_image(analyzer_image(state))
        self.faces['balance'].set(latest_lines(state,'mass',2))
        self.faces['fractions'].set(latest_lines(state,'head_temperature',1))
        self.status.set(('80.0 C','STILL ON' if state.get('heater') else 'STILL OFF'))
        volumes = state.get('liquid_volumes',{})
        def fill(mesh,x,y,z,radius,ml,maxheight):
            h = max(.0001,min(maxheight,ml*1e-6/(3.14159265*radius**2)))
            update_mesh(mesh,place(geo.lathe([(0,0),(radius,0),(radius,h),(0,h)],segments=48),x,y,z))
        fill(self.flask_liquid,-.56,-.14,.164,.034,volumes.get('feed',0),.045)
        fill(self.product_liquid,.12,-.34,.114,.021,volumes.get('product',0),.065)
        for j,mesh in enumerate(self.receiver_liquids):
            x,y,z = self.receiver_position(j)
            fill(mesh,x,y,z+.004,.022,volumes.get('fraction'+str(j+1),0),.065)
        from pxr import UsdGeom
        distilling = state.get('heater',False) or state.get('fraction_count',0)>0
        for name in ('Condenser','InnerTube','Clamp','CoolingPort0','CoolingPort1','CoolingHose0','CoolingHose1'):
            UsdGeom.Imageable(self.stage.GetPrimAtPath(self.bench_path+'/Reaction/'+name)).CreateVisibilityAttr().Set('invisible' if distilling else 'inherited')
        UsdGeom.Imageable(self.stage.GetPrimAtPath(self.bench_path+'/Distillation')).CreateVisibilityAttr().Set('inherited' if distilling else 'invisible')
        for mesh in (self.upper,self.lower):
            UsdGeom.Imageable(mesh).GetVisibilityAttr().Set('inherited' if state.get('phases') else 'invisible')

    def camera_view(self,view):
        if view == 'reaction':
            return ([-.90,-.85,1.10],[-.53,-.12,.75])
        if view == 'separation':
            return ([.18,-.82,.92],[-.08,-.14,.72])
        return super().camera_view(view)
