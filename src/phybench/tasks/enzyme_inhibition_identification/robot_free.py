"""Separate sample preparation actions and immutable kinetic display events."""
from phybench.core.sparse_observation import sparse_fault
import copy
import secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin,require_numbers
from phybench.robot_free.evidence_receipts import received,mark,delivered_views
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import EnzymeModel
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview','reaction_trace','kinetic_values','spectrophotometer','sample_rack','instruments')
class EnzymeLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('absorbance',), row_filter=lambda row, event: row.get('point') == 1)

    accepts_equivalent_observation_ids = True
    review_observation_fields = {
        "reading_id": ("reading_id",), "event_id": ("event_id",), "sample_id": ("sample_id",),
    }
    difficulties = ("L1", "L2", "L3", "L4")
    task_id='enzyme_inhibition_identification';views=VISUAL_VIEWS
    instrument_views=('kinetic_values','spectrophotometer')
    operations=('measure_standard','load_cuvette','dispense','fill_buffer','add_enzyme','acquire','commit_prediction')
    measurement_units={'absorbance':'AU','elapsed_s':'s'}
    measurement_views={'absorbance':'kinetic_values','elapsed_s':'kinetic_values'}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=EnzymeModel(self.seed,self.difficulty)
        self._episode=secrets.token_hex(4);self._evidence_receipts=set();self.events=[];self.predictions=[];self.sample=None;self._sample_count=0;self._kinetic_count=0
    def supplement_reference_review(self, draft, remember):
        from .reference_review import supplement
        supplement(self, draft, remember)

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self, {"tools":["help","state_hypothesis",*getattr(self,"operations",()),"observe" if self.visual_only else "read_instruments","submit"]})
    def measure_standard(self,concentration_mM):
        def action():
            c=number(concentration_mM,0,.1,'concentration_mM');eid=f'{self._episode}-e{len(self.events):03d}'
            row=self._record('absorbance',round(self._model.blank+self._model.gain*c,4),'AU',event_id=eid,concentration_mM=c)
            self.events.append(dict(event_id=eid,kind='standard',concentration_mM=c,reading_ids=[row['reading_id']],anomaly=False))
            return {'event_id':eid}
        return self._operation('measure_standard',{'concentration_mM':concentration_mM},action)
    def load_cuvette(self):
        def action():
            self._sample_count+=1;self.sample=dict(sample_id=f'{self._episode}-c{self._sample_count}',loaded_after_event=len(self.events),load_request=self._calls,substrate=0.,inhibitor=0.,dispensed=[],filled=False,started=False,acquired=False)
            return {'sample_id':self.sample['sample_id']}
        return self._operation('load_cuvette',{},action)
    def dispense(self,reagent,volume_ul):
        def action():
            if reagent not in ('substrate','inhibitor'):raise ValueError('reagent must be substrate or inhibitor')
            v=number(volume_ul,5 if reagent=='substrate' else 0,800 if reagent=='substrate' else 300,'volume_ul')
            if not self.sample or self.sample['filled']:raise ValueError('load an empty cuvette before dispensing')
            if reagent in self.sample['dispensed']:raise ValueError('each stock may be dispensed once per cuvette')
            if self.sample['substrate']+self.sample['inhibitor']+v>980:raise ValueError('stock volume exceeds 980 uL')
            self.sample[reagent]=v;self.sample['dispensed'].append(reagent)
            return {'sample_id':self.sample['sample_id'],'reagent':reagent,'delivered_ul':v}
        return self._operation('dispense',dict(reagent=reagent,volume_ul=volume_ul),action)
    def fill_buffer(self):
        def action():
            if not self.sample or set(self.sample['dispensed'])!={'substrate','inhibitor'} or self.sample['filled']:raise ValueError('dispense both stock settings before filling buffer')
            self.sample['filled']=True
            return {'sample_id':self.sample['sample_id'],'filled_volume_ul':980}
        return self._operation('fill_buffer',{},action)
    def add_enzyme(self):
        def action():
            if not self.sample or not self.sample['filled'] or self.sample['started']:raise ValueError('fill a fresh cuvette before adding enzyme')
            self.sample['started']=True
            return {'sample_id':self.sample['sample_id'],'added_ul':20,'final_volume_ul':1000}
        return self._operation('add_enzyme',{},action)
    def acquire(self,duration_s):
        def action():
            duration=round(number(duration_s,10,120,'duration_s')*10)/10
            if not self.sample or not self.sample['started'] or self.sample['acquired']:raise ValueError('start a fresh reaction before acquisition')
            s=self.sample['substrate']*.01;i=self.sample['inhibitor']*.005
            eid=f'{self._episode}-e{len(self.events):03d}';first=len(self._displayed)
            times=[0.,round(duration/2,1),duration]
            values=self._model.absorbance(s,i,times)
            anomaly=self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, self.task_id, self._kinetic_count)
            for index,(t,a) in enumerate(zip(times,values)):
                if anomaly and index==1:a+=self._model.anomaly_sign*.018
                self._record('elapsed_s',t,'s',event_id=eid,sample_id=self.sample['sample_id'],point=index)
                self._record('absorbance',round(float(a),4),'AU',event_id=eid,sample_id=self.sample['sample_id'],point=index)
            self.events.append(dict(event_id=eid,kind='kinetic',substrate=s,inhibitor=i,duration=duration,
                sample_id=self.sample['sample_id'],load_request=self.sample['load_request'],anomaly=anomaly,reading_ids=[r['reading_id'] for r in self._displayed[first:]]))
            self.sample['acquired']=True;self._kinetic_count+=1
            return {'event_id':eid,'sample_id':self.sample['sample_id']}
        return self._operation('acquire',{'duration_s':duration_s},action)
    def commit_prediction(self,substrate_mM,inhibitor_mM,duration_s,absorbance):
        def action():
            problem=require_numbers(dict(substrate_mM=substrate_mM,inhibitor_mM=inhibitor_mM,duration_s=duration_s,absorbance=absorbance),('substrate_mM','inhibitor_mM','duration_s','absorbance'))
            if problem:raise ValueError(problem)
            s=number(substrate_mM,.05,8,'substrate_mM');i=number(inhibitor_mM,0,1.5,'inhibitor_mM')
            d=round(number(duration_s,10,120,'duration_s')*10)/10;a=number(absorbance,-.1,1.5,'absorbance')
            if s/.01+i/.005>980:raise ValueError('mixture exceeds volume capacity')
            if self.predictions and self.predictions[-1]['after_event']==len(self.events):raise ValueError('acquire the pending target before revising')
            if any(e['kind']=='kinetic' and abs(e['substrate']-s)<1e-9 and abs(e['inhibitor']-i)<1e-9 for e in self.events):raise ValueError('predict a previously unmeasured composition')
            self.predictions.append(dict(substrate=s,inhibitor=i,duration=d,absorbance=a,after_event=len(self.events),lock_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]))
            return {'prediction_id':str(len(self.predictions)-1)}
        return self._operation('commit_prediction',dict(substrate_mM=substrate_mM,inhibitor_mM=inhibitor_mM,duration_s=duration_s,absorbance=absorbance),action)
    def submit(self, model_class, vmax, km, ki, rho, ks, measurements=None, reasoning=''):
        answer=dict(model_class=model_class,vmax=vmax,km=km,ki=ki,rho=rho,ks=ks,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return {'submitted':True}
        return self._operation('submit',answer,action)
    def _record(self,instrument,value,unit,**condition):
        row=super()._record(instrument,value,unit,**condition)
        row['reading_id']=condition['event_id']+(':'+('t' if instrument=='elapsed_s' else 'a')+str(condition['point']) if 'point' in condition else ':a')
        return row
    def reference_readings(self):
        self._display_oracle=True;mark(self,[r['reading_id'] for r in self._displayed])
        return super().reference_readings()
    def _visible_ids(self,views):
        ids=[]
        if 'kinetic_values' in views:
            event=next((e for e in reversed(self.events) if e['kind']=='kinetic'),None)
            if event:ids.extend(event['reading_ids'])
        if 'spectrophotometer' in views and self.events:ids.append(self.events[-1]['reading_ids'][-1])
        return list(dict.fromkeys(ids))
    def on_capture_succeeded(self,name,arguments,observation):
        mark(self,self._visible_ids(delivered_views(observation)))
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]))
        self._prepared_capture=(name,copy.deepcopy(arguments),[
            (str(Path(frame['image_path']).resolve()),self._visible_ids({frame.get('view') or frame.get('camera')}))
            for frame in frames if isinstance(frame,dict) and frame.get('image_path')])
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        selected={str(Path(frame['image_path']).resolve()) for frame in selected_images if frame.get('image_path')}
        if not hasattr(self,'_queued_visual_receipts'):self._queued_visual_receipts=set()
        self._queued_visual_receipts.update(identifier for path,identifiers in pending[2] if path in selected for identifier in identifiers)
    def on_model_inputs_delivered(self):
        mark(self,getattr(self,'_queued_visual_receipts',set()));self._queued_visual_receipts=set()
    def capture_request(self,name,arguments,result):
        request=super().capture_request(name,arguments,result)
        if request and name=='measure_standard':request.update(view='spectrophotometer',capture_mode='single')
        if request and name=='acquire':request.update(view='kinetic_values',capture_mode='views',views=['kinetic_values','reaction_trace'])
        return request
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,sample=self.sample))
    def truth(self):return self._model.truth()
class EnzymeVisualLab(EnzymeLab):visual_only=True
def create_lab(**kwargs):return EnzymeLab(**kwargs)
def create_visual_lab(**kwargs):return EnzymeVisualLab(**kwargs)
from .reference_agent import reference_solve
from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
