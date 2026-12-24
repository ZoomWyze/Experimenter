"""Optical source, two supported analyzer arms and coincidence counter."""
from pxr import Gf, UsdGeom
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place, author_mesh
from phybench.labkit.research_bench import ResearchBench
BENCH_ORIGIN=(0.,0.,.47)

class BellCorrelationIdentificationBench(ResearchBench):
    def build(self):
        self.foundation('COINCIDENCE COUNTER','ACQUIRED CORRELATION')
        self.box('OpticalBreadboard',(0,-.19,.058),(1.05,.48,.036),self.metal)
        self.box('Source/Housing',(0,-.03,.1425),(.15,.15,.13),self.case)
        self.cylinder('Source/Crystal',(0,-.03,.2075),.025,.035,self.blue)
        self.box('Source/Pedestal',(0,-.03,.07675),(.12,.12,.0015),self.case)
        self.box('PhasePlate/Foot',(-.30,-.145,.092),(.09,.045,.032),self.metal)
        self.box('PhasePlate/Post',(-.30,-.145,.156),(.014,.014,.096),self.metal)
        self.box('PhasePlate/Retarder',(-.30,-.145,.220),(.065,.012,.050),self.blue)
        self.box('Compensator/Foot',(.30,-.145,.092),(.09,.045,.032),self.metal)
        self.box('Compensator/Post',(.30,-.145,.156),(.014,.014,.096),self.metal)
        self.box('Compensator/Retarder',(.30,-.145,.220),(.065,.012,.050),self.blue)
        self.handles=[]
        for label,x in [('Alice',-.30),('Bob',.30)]:
            self.box(label+'/Rail',(x,-.23,.0885),(.06,.37,.025),self.metal)
            self.box(label+'/Post',(x,-.20,.1345),(.025,.025,.067),self.metal)
            ring=geo.lathe([(.038,0),(.052,0),(.052,.016),(.038,.016),(.038,0)],segments=64)
            self._mesh(label+'/AnalyzerRing',place(ring,x,-.20,.22,rotations=(('x',90),)),self.case)
            from phybench.labkit.precision_hardware import vernier_ring, collar
            self._mesh(label+"/Dial",place(collar(.038,.054,.003),x,-.216,.22,
                       rotations=(("x",90),)),self.metal)
            self._mesh(label+"/Index",place(vernier_ring(.053,.010),x,-.2191,.22,
                       rotations=(("x",90),)),self.case)
            path=f'{self.bench_path}/{label}/Polarizer'
            xf=UsdGeom.Xform.Define(self.stage,path)
            xf.AddTranslateOp().Set(Gf.Vec3d(x,-.2215,.22))
            self.handles.append(xf.AddRotateYOp())
            # Orientation marker belongs on the rim, outside the clear aperture.
            author_mesh(self.stage,path+'/Axis',place(geo.rounded_box((.003,.005,.022),.001),0,0,.048),self.blue)
            self.box(label+'/DetectorFoot',(x,-.39,.10175),(.09,.075,.0515),self.metal)
            self.box(label+'/Detector',(x,-.39,.18),(.105,.08,.105),self.case)
            aperture=geo.lathe([(.012,0),(.022,0),(.022,.008),(.012,.008),(.012,0)],segments=48)
            self._mesh(label+'/DetectorAperture',place(aperture,x,-.342,.22,rotations=(('x',90),)),self.metal)
            # Supported turning mirrors connect the two source outputs to the
            # parallel analyzer/detector arms at one optical axis height.
            self.box(label+'/MirrorFoot',(x,-.08,.085),(.06,.06,.018),self.case)
            self.box(label+'/MirrorPost',(x,-.08,.150),(.014,.014,.112),self.metal)
            self.box(label+'/MirrorBlock',(x,-.08,.220),(.028,.028,.035),self.metal)
        # Support rails stay below the clear optical axis. Opaque bars must not
        # be drawn through the analyzer/detector apertures as if they were beams.
        for label,x in [('Alice',-.30),('Bob',.30)]:
            self.box(label+'/SourceRail',((x+(-.075 if x<0 else .075))/2,-.08,.084),
                     (abs(x)-.075,.018,.016),self.case)
        self.set_state({});return self
    def set_state(self,state):
        a,b=state.get('alpha_deg',0),state.get('beta_deg',0)
        for op,angle in zip(self.handles,(a,b)):op.Set(float(angle))
        events=state.get('events',[]);c=events[-1]['conditions'] if events else {}
        self.show_readings(state,'COINCIDENCE COUNTER',f"a={c.get('alpha_deg',a):g} b={c.get('beta_deg',b):g} p={c.get('phase_deg',state.get('phase_deg',0)):g} c={c.get('retardance_deg',state.get('retardance_deg',0)):g} deg; {c.get('exposure_s',0):g}s")
        byid={r['reading_id']:r for r in state.get('displayed',[])};xs=[];ys=[]
        for i,event in enumerate(events):
            rr=[byid[k]['value'] for k in event['reading_ids'] if k in byid]
            if len(rr)==4 and sum(rr):xs.append(i);ys.append((rr[0]+rr[3]-rr[1]-rr[2])/sum(rr))
        self.faces['plot'].set_plot(xs,ys,x_label='event index',y_label='E (displayed)',connect=False,y_range=(-1.5,1.5))
