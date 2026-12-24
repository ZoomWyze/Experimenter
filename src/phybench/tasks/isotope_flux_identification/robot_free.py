"""Independent isotope samples, calibrated raw ion areas, immutable events."""
from phybench.core.sparse_observation import sparse_fault
import copy
import secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin,require_numbers
from phybench.robot_free.evidence_receipts import received,mark
from phybench.robot_free.user_arithmetic import UserArithmetic
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import IsotopeModel,TRACERS,CHANNELS,ATOM_MAPS
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview','tracer_rack','isotope_cluster','fragment_spectrum','instruments')
class IsotopeLab(UserArithmetic,OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('ion_area',), row_filter=lambda row, event: row.get('mass_offset') == 1)

    difficulties = ("L1", "L2", "L3", "L4")
    task_id='isotope_flux_identification';views=VISUAL_VIEWS;instrument_views=('isotope_cluster','fragment_spectrum')
    operations=('measure_reference','prepare_sample','select_channel','inject','commit_prediction')
    measurement_units={'ion_area':'count'};measurement_views={'ion_area':'fragment_spectrum'}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=IsotopeModel(self.seed,self.difficulty);self.samples=[];self.channel='GAP_full';self.events=[];self.predictions=[]
        self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self,{'tools':['help','state_hypothesis',*self.operations,'observe' if self.visual_only else 'read_instruments','submit']})
    def _sample_id(self,sid):
        if type(sid) is not int or not 0<=sid<len(self.samples):raise ValueError('sample_id must be an existing integer aliquot ID')
        return sid
    def prepare_sample(self,pattern):
        def action():
            if pattern not in TRACERS:raise ValueError('select an available tracer pattern')
            if len(self.samples)>=12:raise ValueError('no sample slots remain')
            self.samples.append(pattern);return {'sample_id':len(self.samples)-1}
        return self._operation('prepare_sample',{'pattern':pattern},action)
    def select_channel(self,channel):
        def action():
            if channel not in CHANNELS:raise ValueError('unknown calibrated fragment channel')
            self.channel=channel
        return self._operation('select_channel',{'channel':channel},action)
    def _acquire(self,sample_id,reference=False):
        if reference:values=[.25,.25,.25,.25];pattern='certified';sid=-1;channel='reference'
        else:
            sid=self._sample_id(sample_id);pattern=self.samples[sid];channel=self.channel;values=self._model.measure(pattern,channel)
        eid=f'{self._episode}-e{len(self.events):03d}';first=len(self._displayed)
        anomaly=not reference and sparse_fault(self.seed, self.task_id, sum(e['kind']=='sample' for e in self.events)) and self.difficulty in ('L2', 'L4')
        for k,value in enumerate(values):self._record('ion_area',round(10000*float(value)+(600 if anomaly and k==1 else 0)),'count',event_id=eid,mass_offset=k)
        self.events.append({'event_id':eid,'kind':'reference' if reference else 'sample','sample_id':sid,'pattern':pattern,'channel':channel,'anomaly':anomaly,'acquired_request':self._calls,'reading_ids':[r['reading_id'] for r in self._displayed[first:]]})
        return {'event_id':eid,'sample_id':sid,'channel':channel}
    def inject(self,sample_id):return self._operation('inject',{'sample_id':sample_id},lambda:self._acquire(sample_id))
    def measure_reference(self):return self._operation('measure_reference',{},lambda:self._acquire(-1,True))
    def commit_prediction(self,sample_id,areas):
        def action():
            sid=self._sample_id(sample_id)
            if any(e['kind']=='sample' and e['pattern']==self.samples[sid] and e['channel']==self.channel for e in self.events):raise ValueError('choose an unmeasured tracer-channel condition')
            if not isinstance(areas,list) or len(areas)!=len(CHANNELS[self.channel][1])+1:raise ValueError('areas must cover M+0 through all fragment carbons')
            if any(require_numbers({'value':v},('value',)) for v in areas):raise ValueError('areas must be finite JSON numbers')
            values=[number(v,0,12000,'area') for v in areas];self.predictions.append({'sample_id':sid,'pattern':self.samples[sid],'channel':self.channel,'values':values,'after_event':len(self.events),'lock_request':self._calls,'obtained_ids':[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]});return {'prediction_locked':True,'prediction_id':str(len(self.predictions)-1)}
        return self._operation('commit_prediction',{'sample_id':sample_id,'areas':areas},action)
    def submit(self, ox_flux, reverse_flux, feed_dilution, inactive_pentose, network_class, measurements=None, reasoning=''):
        answer=dict(ox_flux=ox_flux,reverse_flux=reverse_flux,feed_dilution=feed_dilution,inactive_pentose=inactive_pentose,network_class=network_class,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return {'submitted':True}
        return self._operation('submit',answer,action)
    def _record(self,instrument,value,unit,**condition):
        row=super()._record(instrument,value,unit,**condition);row['reading_id']=condition['event_id']+':M'+str(condition['mass_offset']);return row
    def reference_readings(self):
        rows=super().reference_readings()
        if rows:self._display_oracle=True;mark(self,[r['reading_id'] for r in rows])
        return rows
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]));latest=self.events[-1]['reading_ids'] if self.events else []
        self._prepared_capture=(name,copy.deepcopy(arguments),[(str(Path(f['image_path']).resolve()),list(latest) if (f.get('view') or f.get('camera'))=='fragment_spectrum' else []) for f in frames if isinstance(f,dict) and f.get('image_path')])
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        selected={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')}
        self._queued_visual_receipts.update(i for path,ids in pending[2] if path in selected for i in ids)
    def on_model_inputs_delivered(self):
        if self._submitted_answer is None:mark(self,self._queued_visual_receipts)
        self._queued_visual_receipts=set()
    def capture_request(self,name,arguments,result):
        request=super().capture_request(name,arguments,result)
        if request and name in ('inject','measure_reference'):request.update(view='fragment_spectrum',capture_mode='views',views=['fragment_spectrum','isotope_cluster'])
        if request:request['tag']=f'{self._episode}-{self._calls}-{request["tag"]}'[:63]
        return request
    def scene_state(self):return copy.deepcopy({'displayed':self._displayed,'events':self.events,'samples':self.samples,'channel':self.channel})
    def truth(self):return self._model.truth()
class IsotopeVisualLab(IsotopeLab):visual_only=True
def create_lab(**kwargs):return IsotopeLab(**kwargs)
def create_visual_lab(**kwargs):return IsotopeVisualLab(**kwargs)
from .evaluator import evaluate_episode
from .reference_agent import reference_solve


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
