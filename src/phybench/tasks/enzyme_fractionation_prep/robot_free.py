from phybench.robot_free.calculator import CalculationTools
from phybench.robot_free.user_arithmetic import UserArithmetic
"""Finite aliquots, mother-liquid entrainment, immutable assays and finite-bath dialysis."""
import copy,math
import numpy as np
from phybench.robot_free.preparation_outcomes import number
from phybench.robot_free.preparation_outcomes import PreparationLab
from phybench.robot_free.evidence_receipts import delivered_views, mark
from .model import Model,Batch,saturation,split_phase,MW,LEVELS,ACTIVITY_TEMPERATURE_C
from .contract import INSTRUMENT_HELP
from .calculation import liquid_split
from .evaluator import evaluate_episode
from .display import product_reading_ids
VISUAL_VIEWS=('overview','assay','product','fractionation','dialysis')
class ExperimentLab(UserArithmetic, CalculationTools, PreparationLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    difficulties=LEVELS
    task_id='enzyme_fractionation_prep';views=VISUAL_VIEWS;instrument_views=('assay','product')
    operations=('calculate', 'calculate_liquid_split', 'aliquot','set_temperature','add_salt','centrifuge','add_buffer','take_sample','assay','assay_native_activity','commit_plan','load_dialysis','replace_bath','wait_dialysis','recover_dialysis','designate_product','measure_product')
    measurement_units=dict(protein_abs='AU',activity_zero='AU',activity_endpoint='AU',product_volume='mL',product_saturation='fraction',native_rate='U/mL',native_E_abs='AU',native_activity='U/mgE')
    measurement_views={k:('assay' if k.startswith(('protein','activity')) else 'product') for k in measurement_units}
    def __init__(self,**kw):
        super().__init__(**kw);self._model=Model(self.seed,self.difficulty)
        noise=np.random.default_rng([self.seed,942])
        self.anomaly_event=int(noise.integers(0,9));self.anomaly_channel=int(noise.choice([0,2]))
        self.anomaly_delta=float(noise.choice([-1,1]))*float(noise.uniform(.08,.20));self.anomaly_used=False
        self.batches={'feed':Batch(20.,self._model.initial.copy())};self.samples={};self.assays=[];self.fractions=[];self.counter=0;self.pilots={};self.lock=None;self.product=None;self.product_events=[];self.buffer_used=0.;self.salt_used=0.;self.scout_volume=0.;self.dialysis=None;self.discarded_salt=0.;self.last_assay=None;self.native_ids=[]
    def public_setup(self):return copy.deepcopy(INSTRUMENT_HELP)
    def on_capture_succeeded(self,name,arguments,observation):
        views=delivered_views(observation)
        if 'assay' in views and self.last_assay is not None:
            mark(self,self.assays[self.last_assay]['ids'])
        if 'product' in views:
            mark(self,self._product_display_ids())
    def _product_display_ids(self):
        return product_reading_ids(dict(displayed=self._displayed,native_ids=self.native_ids,product_events=self.product_events))
    def capture_request(self,name,arguments,result):
        if self.visual_only and name=='assay' and result.get('success'):
            return dict(view='assay',capture_mode='single',tag='assay')
        return super().capture_request(name,arguments,result)
    def read_instruments(self):
        def action():
            if self.visual_only:raise ValueError('use observe to read the instrument image')
            ids=set(self.assays[self.last_assay]['ids']) if self.last_assay is not None else set()
            ids.update(self._product_display_ids())
            return dict(current=self._public_rows([r for r in self._displayed if r['reading_id'] in ids]))
        return self._operation('read_instruments',{},action)
    def calculate_liquid_split(self,volume_ml,salt_mmol):
        return self._operation('calculate_liquid_split',dict(volume_ml=volume_ml,salt_mmol=salt_mmol),
                               lambda:liquid_split(volume_ml,salt_mmol))
    def _batch(self,batch_id,processing=False):
        if batch_id not in self.batches:raise ValueError('unknown or consumed batch')
        if self.dialysis and self.dialysis['batch']==batch_id:raise ValueError('batch is inside dialysis unit')
        return self.batches[batch_id]
    def _new(self,b):
        self.counter+=1;key='batch'+str(self.counter);self.batches[key]=b;return key
    def aliquot(self,batch_id,volume_ml):
        def action():
            b=self._batch(batch_id);v=number(volume_ml,.1,20,'volume_ml')
            if v>=b.volume:raise ValueError('leave material in source')
            if batch_id=='feed' and (v>1.2 or self.scout_volume+v>3.5):raise ValueError('pre-commit scouting allowance exceeded')
            f=v/b.volume;p=b.protein*f;s=b.salt*f
            out=Batch(v,p.copy(),s,b.temperature,route=list(b.route))
            b.volume-=v;b.protein-=p;b.salt-=s;b.revision+=1
            key=self._new(out)
            if batch_id=='feed':self.scout_volume+=v
            if batch_id=='feed':self.pilots[key]=dict(initial_E=p[0],initial_volume=v)
            return dict(batch_id=key,dispensed_volume_ml=v)
        return self._operation('aliquot',dict(batch_id=batch_id,volume_ml=volume_ml),action)
    def set_temperature(self,batch_id,temperature):
        def action():
            b=self._batch(batch_id,True);t=number(temperature,4,20,'temperature')
            if saturation(b.volume,b.salt,t)>.9:raise ValueError('saturation exceeds calibrated range')
            b.temperature=t;b.revision+=1
        return self._operation('set_temperature',dict(batch_id=batch_id,temperature=temperature),action)
    def add_salt(self,batch_id,mass_g):
        def action():
            b=self._batch(batch_id,True);g=number(mass_g,.00001,20,'mass_g');v=b.volume+.54*g;s=b.salt+g/MW*1000
            if self.salt_used+g>30 or v>40 or saturation(v,s,b.temperature)>.9:raise ValueError('salt inventory, batch capacity or calibrated saturation exceeded')
            b.volume=v;b.salt=s;b.revision+=1;self.salt_used+=g
        return self._operation('add_salt',dict(batch_id=batch_id,mass_g=mass_g),action)
    def centrifuge(self,batch_id):
        def action():
            b=self._batch(batch_id,True)
            if b.volume<.1:raise ValueError('insufficient working volume')
            sup,pel=split_phase(self._model,b)
            stage=dict(temperature=b.temperature,saturation=saturation(b.volume,b.salt,b.temperature),source=batch_id)
            sup.route=list(b.route)+[dict(stage,retained='supernatant')];pel.route=list(b.route)+[dict(stage,retained='pellet')]
            a=self._new(sup);p=self._new(pel)
            self.fractions.append(dict(source=batch_id,supernatant=a,pellet=p,sequence=self._calls))
            del self.batches[batch_id]
            return dict(supernatant_id=a,pellet_id=p)
        return self._operation('centrifuge',dict(batch_id=batch_id),action)
    def add_buffer(self,batch_id,volume_ml):
        def action():
            b=self._batch(batch_id,True);v=number(volume_ml,.05,40,'volume_ml')
            if b.volume+v>40 or self.buffer_used+v>400:raise ValueError('batch capacity or buffer inventory exceeded')
            b.volume+=v;b.kind='liquid';b.revision+=1;self.buffer_used+=v
        return self._operation('add_buffer',dict(batch_id=batch_id,volume_ml=volume_ml),action)
    def take_sample(self,batch_id):
        def action():
            b=self._batch(batch_id)
            if b.volume<.1:raise ValueError('insufficient sample volume')
            source_volume=b.volume
            f=.05/b.volume;p=self._model.dissolved(b)*f;s=b.salt*f
            sample=dict(batch=batch_id,protein=p.copy(),salt=s,volume=.05,temperature=b.temperature,source_volume=source_volume,revision=b.revision,route=copy.deepcopy(b.route),sequence=self._calls)
            b.volume-=.05;b.protein-=p;b.salt-=s
            key='sample'+str(len(self.samples));self.samples[key]=sample
            return dict(sample_id=key,dispensed_volume_ml=.05)
        return self._operation('take_sample',dict(batch_id=batch_id),action)
    def assay(self,sample_id):
        def action():
            if sample_id not in self.samples:raise ValueError('unknown sample')
            old=next((e for e in self.assays if e['sample']==sample_id),None)
            if old:
                self.last_assay=old['index'];return dict(event=old['index'],stored=True,original_reading_ids=old['ids'])
            s=self.samples[sample_id];c=s['protein']/s['volume'];values=[.01+.1*sum(c),.02,.02+.3*c[0]];eid=len(self.assays)
            if self.difficulty in ('L2','L4') and eid==self.anomaly_event:
                values[self.anomaly_channel]+=self.anomaly_delta
                self.anomaly_used=True
            ids=[self._record(k,round(float(v),4),u,event=eid,sample=sample_id)['reading_id'] for (k,u),v in zip(list(self.measurement_units.items())[:3],values)]
            self.assays.append(dict(index=eid,sample=sample_id,batch=s['batch'],revision=s['revision'],ids=ids,sequence=self._calls,route=s['route']));self.last_assay=eid
            return dict(event=eid)
        return self._operation('assay',dict(sample_id=sample_id),action)
    def assay_native_activity(self,sample_id):
        def action():
            if sample_id not in self.samples:raise ValueError('unknown sample')
            sample=self.samples[sample_id]
            if 'native_channels' not in sample:
                # Independent calibrated raw channels at a fixed assay condition.
                # E absorption is a matrix-corrected mass assay; rate is measured
                # in the original salt matrix without diluting inhibition away.
                c=float(sample['protein'][0]/sample['volume'])
                sat=saturation(sample['volume'],sample['salt'],ACTIVITY_TEMPERATURE_C)
                rate=round(100*c/(1+self._model.inhibition*sat),3)
                absorbance=round(.02+.3*c,4)
                measured_c=(absorbance-.02)/.3
                channels=[('native_rate',rate,'U/mL'),('native_E_abs',absorbance,'AU')]
                if measured_c>=.001:
                    channels.append(('native_activity',round(rate/measured_c,2),'U/mgE'))
                sample['native_channels']=channels
            self.native_ids=[self._record(k,v,u,sample=sample_id)['reading_id'] for k,v,u in sample['native_channels']]
            return dict(normalization_available=len(sample['native_channels'])==3)
        return self._operation('assay_native_activity',dict(sample_id=sample_id),action)
    def commit_plan(self,temperature,lower_saturation,upper_saturation,predicted_purity,predicted_recovery):
        def action():
            if self.lock is not None:raise ValueError('plan already committed')
            t=number(temperature,4,20,'temperature');lo=number(lower_saturation,.05,.8,'lower_saturation');hi=number(upper_saturation,.1,.9,'upper_saturation')
            if hi<=lo:raise ValueError('upper cut must exceed lower cut')
            pp=number(predicted_purity,0,1,'predicted_purity');pr=number(predicted_recovery,0,1,'predicted_recovery')
            self.lock=dict(temperature=t,lower_saturation=lo,upper_saturation=hi,predicted_purity=pp,predicted_recovery=pr,sequence=self._calls)
        return self._operation('commit_plan',dict(temperature=temperature,lower_saturation=lower_saturation,upper_saturation=upper_saturation,predicted_purity=predicted_purity,predicted_recovery=predicted_recovery),action)
    def load_dialysis(self,batch_id):
        def action():
            b=self._batch(batch_id,True)
            if self.dialysis is not None:raise ValueError('dialysis unit occupied')
            self.dialysis=dict(batch=batch_id,bath_volume=0.,bath_salt=0.)
        return self._operation('load_dialysis',dict(batch_id=batch_id),action)
    def replace_bath(self,volume_ml):
        def action():
            v=number(volume_ml,100,150,'volume_ml')
            if not self.dialysis:raise ValueError('load dialysis first')
            if self.buffer_used+v>400:raise ValueError('buffer inventory exhausted')
            self.discarded_salt+=self.dialysis['bath_salt'];self.dialysis.update(bath_volume=v,bath_salt=0.);self.buffer_used+=v
        return self._operation('replace_bath',dict(volume_ml=volume_ml),action)
    def wait_dialysis(self,duration):
        def action():
            t=number(duration,1,30,'duration')
            if not self.dialysis or not self.dialysis['bath_volume']:raise ValueError('fresh bath required')
            d=self.dialysis;b=self.batches[d['batch']];total=b.salt+d['bath_salt'];eq=total*b.volume/(b.volume+d['bath_volume']);salt=eq+(b.salt-eq)*math.exp(-t/3)
            b.salt=salt;d['bath_salt']=total-salt;b.revision+=1
        return self._operation('wait_dialysis',dict(duration=duration),action)
    def recover_dialysis(self):
        def action():
            if not self.dialysis:raise ValueError('dialysis unit empty')
            key=self.dialysis['batch'];self.discarded_salt+=self.dialysis['bath_salt'];self.dialysis=None;return dict(batch_id=key)
        return self._operation('recover_dialysis',{},action)
    def designate_product(self,batch_id):
        def action():
            self._batch(batch_id)
            if self.product is not None:raise ValueError('one irreversible product designation allowed')
            self.product=batch_id
        return self._operation('designate_product',dict(batch_id=batch_id),action)
    def measure_product(self):
        def action():
            b=self._batch(self.product)
            ids=[self._record('product_volume',round(b.volume,3),'mL',batch=self.product)['reading_id'],self._record('product_saturation',round(saturation(b.volume,b.salt,b.temperature),4),'fraction',batch=self.product)['reading_id']]
            self.product_events.append(dict(ids=ids,revision=b.revision,volume=b.volume,sequence=self._calls,batch=self.product))
        return self._operation('measure_product',{},action)
    def submit(self,measurements=None,reasoning=""):
        answer=dict(measurements=measurements,reasoning=reasoning)
        def action():
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)
    def truth(self):return self._model.truth()
    def scene_state(self):
        return dict(displayed=copy.deepcopy(self._displayed),assays=copy.deepcopy(self.assays),last_assay=self.last_assay,product_events=copy.deepcopy(self.product_events),product=self.product,batch_count=len(self.batches),dialysis=bool(self.dialysis),buffer_used=self.buffer_used,native_ids=list(self.native_ids))
class VisualLab(ExperimentLab):visual_only=True
def create_lab(*,seed,output_dir,difficulty=None):
    return ExperimentLab(seed=seed,output_dir=output_dir,difficulty=difficulty)
def create_visual_lab(*,seed,output_dir,difficulty=None):
    return VisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)
def reference_solve(lab):
    from .reference import solve
    return solve(lab)
DEMO_SHOTS={'assay':('assay',),'measure_product':('product',),'centrifuge':('fractionation',),'wait_dialysis':('dialysis',)}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
