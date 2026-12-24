"""Atomic waveforms preserve magnetic state and record immutable display samples."""
from phybench.core.sparse_observation import sparse_fault
import copy
import hashlib
import secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import mark,received
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import HysteresisModel,MU0
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview','coil_sample','hysteresis_scope','flux_meter','instruments')
class HysteresisLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(
            self,
            ('flux_density',),
            row_filter=lambda row, event: row.get('point') == event.get('anomaly_point', event['points'] // 2),
        )

    difficulties = ("L1", "L2", "L3", "L4")
    task_id='hysteresis_memory_identification';views=VISUAL_VIEWS;instrument_views=('hysteresis_scope','flux_meter')
    operations=('connect_reference','connect_sample','ramp_field','hold_field','set_display_page','commit_prediction')
    measurement_units={'field':'A/m','flux_density':'T'};measurement_views={'field':'hysteresis_scope','flux_density':'hysteresis_scope'}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=HysteresisModel(self.seed,self.difficulty);self.connection='sample';self.events=[];self.predictions=[];self.sample_count=0;self.path=[];self.display_page=0
        self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set();self._reference_h=-1800.
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def connect_reference(self):
        def action():self.connection='reference';return dict(connection='certified winding reference')
        return self._operation('connect_reference',{},action)
    def connect_sample(self):
        def action():self.connection='sample';return dict(connection='unknown toroidal specimen')
        return self._operation('connect_sample',{},action)
    def _segment(self,target,duration,points):
        start=self._model.h if self.connection=='sample' else self._reference_h
        eid=f'{self._episode}-e{len(self.events):03d}';first=len(self._displayed)
        self.display_page=0
        informative=self.connection=='sample' and start!=target
        anomaly=informative and sparse_fault(self.seed, self.task_id, self.sample_count) and self.difficulty in ('L2', 'L4')
        anomaly_point=None
        if anomaly and points>=3:
            digest=hashlib.sha256(f'{int(self.seed)}:hysteresis_point:{len(self.events)}'.encode()).digest()
            anomaly_point=1+int.from_bytes(digest[:8],'big')%(points-2)
        history=copy.deepcopy(self.path)
        for i in range(points):
            h=start+(target-start)*i/(points-1)
            if self.connection=='sample':h,b,t=self._model.advance(h,0 if i==0 else duration/(points-1))
            else:b=MU0*h;t=duration*i/(points-1)
            self._record('field',round(h),'A/m',event_id=eid,point=i,time_s=round(duration*i/(points-1),5))
            self._record('flux_density',round(b+(.015 if anomaly and i==anomaly_point else 0),4),'T',event_id=eid,point=i,time_s=round(duration*i/(points-1),5))
        if self.connection=='sample':
            self.path.append((target,duration))
            if informative:self.sample_count+=1
        else:self._reference_h=target
        self.events.append(dict(event_id=eid,kind=self.connection,start=start,target=target,duration=duration,points=points,history=history,anomaly=anomaly,anomaly_point=anomaly_point,reading_ids=[r['reading_id'] for r in self._displayed[first:]],acquired_request=self._calls))
        return dict(event_id=eid)
    def ramp_field(self,target_a_m,duration_s):
        def action():return self._segment(number(target_a_m,-1800,1800,'target_a_m'),number(duration_s,.1,60,'duration_s'),37)
        return self._operation('ramp_field',dict(target_a_m=target_a_m,duration_s=duration_s),action)
    def hold_field(self,duration_s):
        def action():return self._segment(self._model.h if self.connection=='sample' else self._reference_h,number(duration_s,.1,60,'duration_s'),9)
        return self._operation('hold_field',dict(duration_s=duration_s),action)
    def set_display_page(self,page):
        def action():
            p=number(page,0,2,'page')
            if p!=int(p):raise ValueError('page must be an integer')
            self.display_page=int(p)
            if not self.events:
                return dict(page=int(p),event_id=None,point_range=[])
            event=self.events[-1];lo=self.display_page*18;hi=min(lo+18,event['points'])
            return dict(page=int(p),event_id=event['event_id'],point_range=[lo,hi-1] if hi>lo else [])
        return self._operation('set_display_page',dict(page=page),action)
    def capture_request(self,name,arguments,result):
        if name=='set_display_page' and self.visual_only and result.get('success'):request=dict(view='flux_meter',capture_mode='single',tag='trace_page')
        else:request=super().capture_request(name,arguments,result)
        if request and name in ('ramp_field','hold_field'):request.update(view='hysteresis_scope',capture_mode='views',views=['hysteresis_scope','flux_meter'])
        if request:request['tag']=f'{self._episode}-{self._calls}-{request["tag"]}'[:63]
        return request
    def commit_prediction(self,target_a_m,duration_s,flux_density_t):
        def action():
            target=number(target_a_m,-1800,1800,'target_a_m');duration=number(duration_s,.1,60,'duration_s');value=number(flux_density_t,-1,1,'flux_density_t')
            if self.connection!='sample':raise ValueError('connect the specimen')
            self.predictions.append(dict(target=target,duration=duration,value=value,after_event=len(self.events),history=copy.deepcopy(self.path),
                lock_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]));return dict(prediction_locked=True)
        return self._operation('commit_prediction',dict(target_a_m=target_a_m,duration_s=duration_s,flux_density_t=flux_density_t),action)
    def submit(self, up_fields, down_fields, component_t, tau_s, response_family, measurements=None, reasoning=''):
        answer=dict(up_fields=up_fields,down_fields=down_fields,component_t=component_t,tau_s=tau_s,response_family=response_family,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return {'submitted':True}
        return self._operation('submit',answer,action)
    def _record(self,instrument,value,unit,**condition):
        row=super()._record(instrument,value,unit,**condition)
        row['reading_id']=condition['event_id']+':'+str(condition['point'])+':'+instrument
        return row
    def reference_readings(self):
        rows=super().reference_readings()
        if rows:self._display_oracle=True;mark(self,[r['reading_id'] for r in rows])
        return rows
    def _page_ids(self,event_id=None,page=None):
        if not self.events:return []
        event=next((e for e in self.events if e['event_id']==event_id),None) if event_id is not None else self.events[-1]
        if event is None:return []
        p=self.display_page if page is None else int(page)
        lo=p*18;hi=min(lo+18,event['points'])
        return event['reading_ids'][2*lo:2*hi]
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]))
        bound_event=self.events[-1]['event_id'] if self.events else None
        bound_page=int(self.display_page)
        ids=self._page_ids(event_id=bound_event,page=bound_page)
        self._prepared_capture=(name,copy.deepcopy(arguments),bound_event,bound_page,[(str(Path(f['image_path']).resolve()),list(ids) if (f.get('view') or f.get('camera'))=='flux_meter' else [])
            for f in frames if isinstance(f,dict) and f.get('image_path')])
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        selected={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')}
        self._queued_visual_receipts.update(i for path,ids in pending[4] if path in selected for i in ids)
    def on_model_inputs_delivered(self):
        if self._submitted_answer is None:mark(self,self._queued_visual_receipts)
        self._queued_visual_receipts=set()
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,connection=self.connection,display_page=self.display_page))
    def truth(self):return self._model.truth()
class HysteresisVisualLab(HysteresisLab):visual_only=True
def create_lab(**kwargs):return HysteresisLab(**kwargs)
def create_visual_lab(**kwargs):return HysteresisVisualLab(**kwargs)
from .evaluator import evaluate_episode
from .reference_agent import reference_solve


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
