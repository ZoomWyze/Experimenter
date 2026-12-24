"""Weighed batches retain physical mass and heat history; XRD reads phase peaks."""
from phybench.robot_free.measured_lab import number
from phybench.robot_free.research_lab import ResearchLab,DisplayReference,checked
from .model import SolidModel,MGO,ALUMINA
from .evaluator import evaluate_episode,submission_problem
VISUAL_VIEWS=ResearchLab.views

class SolidLab(ResearchLab):
    task_id='solid_state_spinel_preparation'
    operations=('assay_stock','mix_batch','calcine','grind','scan_xrd','measure_surface_area')
    measurement_units={'oxide_fraction':'g/g','spinel_peak':'relative area','mgo_peak':'relative area','alumina_peak':'relative area','powder_mass_g':'g','surface_area_m2_g':'m2/g'}
    measurement_views={name:'meter' for name in measurement_units}
    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self._model=SolidModel(self.seed,self.difficulty)
        self.stocks={'mgo':6.,'alumina':6.}
        self.batches={}
        self.furnace_hours=0.
    def public_setup(self):
        from .contract import PROMPT,INSTRUMENT_HELP
        return dict(goal=PROMPT,instructions=INSTRUMENT_HELP,
            product_goal={'minimum_powder_g':1.,'minimum_spinel_mass_percent':97.,'minimum_surface_area_m2_g':2.})
    def _batch(self,batch_id):
        if type(batch_id) is not int or batch_id not in self.batches:raise ValueError('Use an existing integer batch_id.')
        return self.batches[batch_id]
    def assay_stock(self,stock):
        def action():
            if stock not in self.stocks or self.stocks[stock]<.010:raise ValueError('The selected stock has no assay aliquot available.')
            self.stocks[stock]-=.010
            return self._acquire_values([('oxide_fraction',self._model.active[stock],'g/g',4)],conditions={'stock':stock},fault_channel='oxide_fraction',fault_offset=.08)
        return self._operation('assay_stock',{'stock':stock},action)
    def mix_batch(self,mgo_g,alumina_g):
        def action():
            mg=round(number(mgo_g,.01,3,'mgo_g'),3)
            al=round(number(alumina_g,.01,3,'alumina_g'),3)
            if len(self.batches)>=6 or mg>self.stocks['mgo'] or al>self.stocks['alumina']:raise ValueError('Insufficient stock or no batch slot available.')
            bid=len(self.batches)
            self.stocks['mgo']-=mg;self.stocks['alumina']-=al
            self.batches[bid]=dict(mgo=mg*self._model.active['mgo'],alumina=al*self._model.active['alumina'],spinel=0.,clock=0.,progress=0.,growth_dose=0.,volatiles=mg*(1-self._model.active['mgo'])+al*(1-self._model.active['alumina']))
            self._scene.update(batch_id=bid,stage='mixed')
            return dict(batch_id=bid,mgo_g=mg,alumina_g=al,stocks_g=dict(self.stocks))
        return self._operation('mix_batch',dict(mgo_g=mgo_g,alumina_g=alumina_g),action)
    def calcine(self,batch_id,temperature_c,hours):
        def action():
            batch=self._batch(batch_id)
            temp=number(temperature_c,1000,1450,'temperature_c')
            duration=number(hours,.25,6,'hours')
            if self.furnace_hours+duration>16:raise ValueError('The furnace time allocation is exhausted.')
            self._model.advance(batch,temp,duration)
            self.furnace_hours+=duration
            self._scene.update(batch_id=batch_id,stage='cooled',temperature_c=temp,furnace_hours=self.furnace_hours)
            return dict(batch_id=batch_id,temperature_c=temp,hours=duration,furnace_hours=self.furnace_hours)
        return self._operation('calcine',dict(batch_id=batch_id,temperature_c=temperature_c,hours=hours),action)
    def grind(self,batch_id):
        def action():
            batch=self._batch(batch_id)
            mass=sum(batch[key] for key in ('mgo','alumina','spinel','volatiles'))
            if mass<=.005:raise ValueError('Insufficient powder for regrinding.')
            for key in ('mgo','alumina','spinel','volatiles'):batch[key]*=(mass-.005)/mass
            # Loose-agglomerate dispersion cannot remove the intraparticle
            # product layer or reverse the cumulative thermal/reaction dose.
            self._scene.update(batch_id=batch_id,stage='reground')
            return {'batch_id':batch_id}
        return self._operation('grind',dict(batch_id=batch_id),action)
    def scan_xrd(self,batch_id):
        def action():
            b=self._batch(batch_id)
            mass=sum(b[key] for key in ('spinel','mgo','alumina','volatiles'))
            values=[(key+'_peak',scale*b[key]/mass,'relative area',1) for key,scale in (('spinel',1000),('mgo',800),('alumina',600))]
            values.append(('powder_mass_g',mass,'g',3))
            self._scene.update(batch_id=batch_id)
            return self._acquire_values(values,conditions=dict(batch_id=batch_id),fault_channel='spinel_peak',fault_offset=.025*values[0][1])
        return self._operation('scan_xrd',dict(batch_id=batch_id),action)
    def submit(self,batch_id,response_model,measurements=None,reasoning='',measurement_assessment=None):
        return self._submit_answer(dict(batch_id=batch_id,response_model=response_model,measurements=measurements,reasoning=reasoning,measurement_assessment=measurement_assessment),submission_problem)
    def measure_surface_area(self,batch_id):
        def action():
            batch=self._batch(batch_id)
            self._scene.update(batch_id=batch_id)
            return self._acquire_values([('surface_area_m2_g',self._model.surface_area(batch),'m2/g',3)],conditions=dict(batch_id=batch_id),fault_channel='surface_area_m2_g',fault_offset=.08)
        return self._operation('measure_surface_area',dict(batch_id=batch_id),action)
    def truth(self):return dict(**self._model.truth(),batches=self.batches)

class SolidVisualLab(SolidLab):visual_only=True
def create_lab(**kwargs):return SolidLab(**kwargs)
def create_visual_lab(**kwargs):return SolidVisualLab(**kwargs)

def reference_solve(lab):
    """Display-only fitted pilot policy; visual execution is an explicit oracle."""
    import math
    import numpy as np
    from .model import SPINEL
    ref=DisplayReference(lab)
    mg=ref.repeat('assay_stock',stock='mgo')['oxide_fraction']
    al=ref.repeat('assay_stock',stock='alumina')['oxide_fraction']
    def mix(active_mass):
        reply=checked(lab.mix_batch(active_mass*MGO/(MGO+ALUMINA)/mg,active_mass*ALUMINA/(MGO+ALUMINA)/al))
        m,a=reply['mgo_g']*mg,reply['alumina_g']*al
        return reply['batch_id'],min(m/MGO,a/ALUMINA)*SPINEL/(m+a)
    pilots=[];initial_area=None
    for temperature in (1250.,1325.):
        bid,purity_ceiling=mix(.35)
        if initial_area is None:initial_area=ref.repeat('measure_surface_area',batch_id=bid)['surface_area_m2_g']
        reacted=[]
        for _ in range(2):
            checked(lab.calcine(bid,temperature,.25))
            fraction=ref.repeat('scan_xrd',batch_id=bid)['spinel_peak']/1000/purity_ceiling
            reacted.append(-math.log(max(1e-8,1-min(fraction,.999999))))
        checked(lab.calcine(bid,temperature,1.5))
        area=ref.repeat('measure_surface_area',batch_id=bid)['surface_area_m2_g']
        growth=((initial_area/area)**2-1)/2.
        pilots.append((temperature,reacted,growth))
    # Fit the union of first-order and product-layer-resistance responses from
    # independent quantized public observations; never read the law label.
    fitted=[]
    for temperature,h,growth in pilots:
        coefficients=np.linalg.solve(np.column_stack((h,np.square(h))),[.25,.5])
        k=1/coefficients[0]
        barrier=max(0.,float(coefficients[1]/coefficients[0]))
        # Curvature below the propagated early-peak quantization is not an
        # identifiable extra coefficient. Prefer the nested first-order fit.
        if barrier<.02:
            barrier=0.
            k=float(np.dot(h,[.25,.5])/np.dot([.25,.5],[.25,.5]))
        fitted.append((temperature,k,barrier,growth))
    barriers=np.array([b for _,_,b,_ in fitted])
    inverse=np.array([1/(t+273.15) for t,_,_ in pilots])
    reaction_fit=np.polyfit(inverse,np.log([k for _,k,_,_ in fitted]),1)
    growth_fit=np.polyfit(inverse,np.log([g for _,_,g in pilots]),1)
    barrier_fit=np.polyfit(inverse,np.log(np.maximum(barriers,1e-12)),1)
    product,purity_ceiling=mix(1.4)
    choices=[]
    for temperature in range(1100,1451,5):
        k=math.exp(float(np.polyval(reaction_fit,1/(temperature+273.15))))
        g=math.exp(float(np.polyval(growth_fit,1/(temperature+273.15))))
        barrier=math.exp(float(np.polyval(barrier_fit,1/(temperature+273.15))))
        for total in np.arange(.25,12.001,.25):
            dose=k*total
            h=2*dose/(1+math.sqrt(1+4*barrier*dose))
            purity=purity_ceiling*(-math.expm1(-h))
            area=initial_area/math.sqrt(1+total*g)
            count=math.ceil(total/6)
            if purity>=.982 and area>=2.12:
                choices.append((count,total,temperature,total/count))
    if not choices:raise RuntimeError('No product window inferred from pilot displays.')
    count,_,temperature,duration=min(choices)
    for i in range(count):
        checked(lab.calcine(product,temperature,duration))
    ref.repeat('scan_xrd',batch_id=product)
    ref.repeat('measure_surface_area',batch_id=product)
    from .transfer import response_program
    ref.submit(batch_id=product,response_model=response_program(reaction_fit,barrier_fit))
    return lab.submitted_answer
