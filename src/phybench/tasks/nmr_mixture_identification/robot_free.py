"""Independent acquisitions with episode-bound records and delivered six-window receipts."""
from phybench.core.sparse_observation import sparse_fault
import copy,secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.user_arithmetic import UserArithmetic
from phybench.robot_free.measured_lab import MeasuredLab,number
from phybench.robot_free.evidence_receipts import mark,received
from .model import NmrModel
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview','sample_rack','spectrum','correlation_map','instruments')
class NmrLab(UserArithmetic,OutcomeLabMixin,MeasuredLab):
 def private_measurement_targets(self):
     from phybench.core.observation_targets import event_channel_targets
     return event_channel_targets(self, ('signal',), row_filter=lambda row, event: row.get('window') == 2)

 difficulties = ("L1", "L2", "L3", "L4")
 task_id='nmr_mixture_identification';views=VISUAL_VIEWS;instrument_views=('spectrum','correlation_map')
 operations=('measure_reference','set_anchor','set_mixing_time','set_diffusion_weight','set_recovery_delay','acquire','commit_prediction')
 measurement_units={'signal':'a.u.'};measurement_views={'signal':'correlation_map'}
 def __init__(self,**kwargs):
  super().__init__(**kwargs);self._model=NmrModel(self.seed,self.difficulty);self.anchor=-1;self.mixing_s=.023;self.b_value=0.;self.recovery_s=-1.;self.events=[];self.predictions=[]
  self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
 def public_setup(self):
     from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
     names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
              "observe" if self.visual_only else "read_instruments", "submit"]
     return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
 def settings(self):return (self.anchor,self.mixing_s,self.b_value,self.recovery_s)
 def _record(self,instrument,value,unit,**condition):
  row=dict(reading_id=f'{self._episode}-r{len(self._displayed):04d}',instrument=instrument,value=float(value),unit=unit,**condition)
  self._displayed.append(row);self._latest[instrument]=row;return row
 def set_anchor(self,window):
  def action():
   x=number(window,-1,5,'window')
   if x!=int(x):raise ValueError('window must be an integer')
   self.anchor=int(x)
  return self._operation('set_anchor',{'window':window},action)
 def set_mixing_time(self,seconds):
  def action():self.mixing_s=number(seconds,.005,.15,'seconds')
  return self._operation('set_mixing_time',{'seconds':seconds},action)
 def set_diffusion_weight(self,b_value):
  def action():self.b_value=number(b_value,0,2,'b_value')
  return self._operation('set_diffusion_weight',{'b_value':b_value},action)
 def set_recovery_delay(self,seconds):
  def action():
   x=number(seconds,-1,5,'seconds')
   if x<0 and x!=-1:raise ValueError('use -1 to disable inversion recovery')
   self.recovery_s=x
  return self._operation('set_recovery_delay',{'seconds':seconds},action)
 def _acquire(self,reference=False):
  if self.anchor==-1 and self.recovery_s!=-1:raise ValueError('select a window before recovery encoding')
  eid=f'{self._episode}-e{len(self.events):03d}';first=len(self._displayed);settings=self.settings()
  values=[1000.]*6 if reference else self._model.signal(*settings)
  anomaly=not reference and sparse_fault(self.seed, self.task_id, sum(e['kind']=='sample' for e in self.events)) and self.difficulty in ('L2', 'L4')
  for w,v in enumerate(values):self._record('signal',round(float(v)+(120 if anomaly and w==2 else 0),1),'a.u.',event_id=eid,window=w)
  self.events.append(dict(event_id=eid,kind='reference' if reference else 'sample',settings=settings,anomaly=anomaly,acquired_request=self._calls,reading_ids=[r['reading_id'] for r in self._displayed[first:]]))
  return dict(event_id=eid,window_order=list(range(6)))
 def acquire(self):return self._operation('acquire',{},lambda:self._acquire())
 def measure_reference(self):return self._operation('measure_reference',{},lambda:self._acquire(True))
 def read_instruments(self):
  def action():
   if self.visual_only:raise ValueError('use observe to read the current image')
   return dict(current=copy.deepcopy(self._displayed[-6:]))
  return self._operation('read_instruments',{},action)
 def commit_prediction(self,signals):
  def action():
   from .evaluator import finite_list
   if not finite_list(signals,6):raise ValueError('signals must contain six finite JSON numbers')
   if any(e['kind']=='sample' and e['settings']==self.settings() for e in self.events):raise ValueError('prediction settings must be unmeasured')
   self.predictions.append(dict(settings=self.settings(),values=list(signals),after_event=len(self.events),lock_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]))
   return dict(prediction_id=str(len(self.predictions)-1))
  return self._operation('commit_prediction',{'signals':signals},action)
 def submit(self, components, diffusion_family, measurements=None, reasoning=''):
  answer=dict(components=components,diffusion_family=diffusion_family,measurements=measurements,reasoning=reasoning)
  def action():
   from .evaluator import submission_problem
   problem=submission_problem(answer)
   if problem:raise ValueError(problem)
   self._submitted_answer=copy.deepcopy(answer);return dict(submitted=True)
  return self._operation('submit',answer,action)
 def reference_readings(self):raise ValueError('CPU tests must explicitly use privileged_reference_readings')
 def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,settings=self.settings()))
 def truth(self):return self._model.truth()
 def on_capture_prepared(self,name,arguments,observation):
  frames=[observation]+list(observation.get('frames',[]));ids=list(self.events[-1]['reading_ids']) if self.events else []
  self._prepared_capture=(name,copy.deepcopy(arguments),[(str(Path(f['image_path']).resolve()),list(ids) if (f.get('view') or f.get('camera'))=='correlation_map' else []) for f in frames if isinstance(f,dict) and f.get('image_path')])
 def on_model_images_selected(self,name,arguments,selected_images):
  pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
  if pending is None or pending[0]!=name or pending[1]!=arguments:return
  paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')};self._queued_visual_receipts.update(i for path,ids in pending[2] if path in paths for i in ids)
 def on_model_inputs_delivered(self):
  if self._submitted_answer is None:mark(self,self._queued_visual_receipts)
  self._queued_visual_receipts=set()
 def capture_request(self,name,arguments,result):
  if not self.visual_only or not result.get('success') or name not in ('acquire','measure_reference','observe'):return None
  view=arguments.get('view','instruments') if name=='observe' else 'correlation_map'
  request=dict(view=view,tag=f'{self._episode}-{self._calls}-{arguments.get("tag",name)}'[:63],capture_mode='single')
  if view=='instruments':request.update(view='correlation_map',capture_mode='views',views=['spectrum','correlation_map'])
  return request
class NmrVisualLab(NmrLab):
 visual_only=True
 def privileged_reference_readings(self):
  rows=copy.deepcopy(self._displayed[-6:]);self._display_oracle=True;mark(self,[r['reading_id'] for r in rows]);return rows

def create_lab(**kwargs):return NmrLab(**kwargs)
def create_visual_lab(**kwargs):return NmrVisualLab(**kwargs)
from .evaluator import evaluate_episode
from .reference_agent import reference_solve


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
