"""Oxide vessels, balance, mortar, furnace and shielded XRD sample drawer."""
from phybench.labkit.research_bench import ResearchBench
from phybench.labkit.instrument_face import InstrumentFace
from phybench.labkit import geometry as geo
from phybench.labkit.usd import place
BENCH_ORIGIN=(0.,0.,.47)

class SolidStateSpinelPreparationBench(ResearchBench):
    def build(self):
        self.foundation('POWDER ANALYSIS','RESOLVED XRD PEAK AREAS')
        for name,x,material in [('MgO',-.48,self.blue),('Alumina',-.36,self.red)]:
            self.cylinder('Stocks/'+name,(x,-.22,.04),.042,.15,self.ceramic)
            self.cylinder('Stocks/'+name+'Cap',(x,-.22,.19),.044,.015,material)
            self.box('Stocks/'+name+'LabelMount',(x,-.2565,.12),(.071,.015,.037),self.ceramic)
            InstrumentFace(self,'StockLabel'+name,(x,-.2641,.12),.07,'STOCK',(name,))
        self.box('Balance/Body',(-.20,-.28,.075),(.17,.20,.07),self.case)
        self.cylinder('Balance/Pan',(-.20,-.28,.11),.065,.008,self.metal)
        bowl=geo.lathe([(0,0),(.055,0),(.075,.06),(.065,.06),(.044,.008),(0,.008)],segments=64)
        self._mesh('Mortar/Bowl',place(bowl,0.,-.32,.04),self.ceramic)
        self.box('Mortar/Pestle',(0.,-.32,.113),(.025,.025,.13),self.ceramic)
        self.box('Furnace/Insulation',(.20,-.14,.17),(.23,.25,.26),self.ceramic)
        self.box('Furnace/Door',(.20,-.272,.19),(.19,.016,.17),self.case)
        self.box('Furnace/Handle',(.20,-.29,.19),(.09,.015,.015),self.metal)
        for x in (.17,.23):
            self.box(f'Furnace/HandleMount{int(x*100)}',(x,-.28125,.19),(.012,.0175,.012),self.metal)
        self.box('XRD/Shield',(.47,-.18,.15),(.23,.30,.22),self.case)
        self.box('XRD/Drawer',(.47,-.35,.075),(.18,.12,.025),self.metal)
        self.cylinder('XRD/PowderHolder',(.47,-.35,.0875),.038,.012,self.ceramic)
        self.box('Adsorption/Body',(-.44,.015,.17),(.18,.17,.26),self.case)
        self.cylinder('Adsorption/SamplePort',(-.44,-.015,.30),.018,.045,self.metal)
        self.box('Adsorption/LabelMount',(-.44,-.074,.242),(.15,.012,.045),self.ceramic)
        InstrumentFace(self,'AdsorptionLabel',(-.44,-.0801,.242),.145,'GAS ADSORPTION',('SURFACE AREA',))
        self.status=InstrumentFace(self,'Process',(.20,-.285,.085),.18,'PROCESS',())
        self.set_state({});return self
    def set_state(self,state):
        bid=state.get('batch_id','--');stage=state.get('stage','ready')
        self.show_readings(state,'POWDER ANALYSIS',f'Batch {bid} | {stage}')
        rows={r['instrument']:r['value'] for r in state.get('readings',[])};xs=[];ys=[]
        for name,angle in [('spinel_peak',36.9),('mgo_peak',42.9),('alumina_peak',43.4)]:
            if name in rows:xs.extend([angle-.05,angle,angle+.05]);ys.extend([0,rows[name],0])
        self.faces['plot'].set_plot(xs,ys,x_label='2theta (deg)',y_label='integrated area',x_range=(35,45),y_range=(0,max([1100]+ys)),caption='Three-phase reduced calibration')
        self.status.set((str(stage),f"{state.get('temperature_c',25):.0f} C",f"{state.get('furnace_hours',0):.2f} h total"))
