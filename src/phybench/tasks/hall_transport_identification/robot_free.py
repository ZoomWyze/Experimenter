from phybench.core.sparse_observation import sparse_fault
from phybench.robot_free.calculator import CalculationTools
from phybench.robot_free.user_arithmetic import UserArithmetic
from .calculation import candidate_response
import copy
import secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import received, mark
from phybench.robot_free.measured_lab import MeasuredLab,number
from .physics import TransportModel, voltage, FAMILIES
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview', 'sample_contacts', 'instruments', 'transport_plot')
class ExperimentLab(UserArithmetic, CalculationTools, OutcomeLabMixin, MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('transverse_mv',))

    difficulties = ("L1", "L2", "L3", "L4")
    candidate_response = staticmethod(candidate_response)
    task_id='hall_transport_identification';views=VISUAL_VIEWS;instrument_views=('instruments',)
    operations=('calculate', 'calculate_candidates', 'set_field', 'set_current', 'acquire', 'calculate_response', 'commit_prediction')
    measurement_units={'field_t': 'T', 'current_ma': 'mA', 'longitudinal_mv': 'mV', 'transverse_mv': 'mV'}
    measurement_views={k:'instruments' for k in measurement_units}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=TransportModel(self.seed,self.difficulty)
        self.events=[];self.predictions=[];self.current=0.2
        self.field=0.
        self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def set_current(self,current_ma):
        def action():
            v=round(number(current_ma,-1,1,'current_ma'),3)
            if abs(v)<.05:raise ValueError('use an absolute current of at least 0.05 mA')
            self.current=v;return {'current_setpoint_ma':v}
        return self._operation('set_current',{'current_ma':current_ma},action)
    def set_field(self,field_t):
        def action():
            self.field=round(number(field_t,-2,2,'field_t'),3)
            return {'field_setpoint_t':self.field}
        return self._operation('set_field',{'field_t':field_t},action)

    def calculate_response(self,density_fast,density_slow,mobility_fast,mobility_slow,carrier_family,contact_mix,offset_mv,conditions,density_middle=0.,mobility_middle=0.):
        """Evaluate a user-specified tensor, without specimen access or fitting."""
        arguments=dict(density_fast=density_fast,density_slow=density_slow,mobility_fast=mobility_fast,
                       mobility_slow=mobility_slow,carrier_family=carrier_family,contact_mix=contact_mix,
                       offset_mv=offset_mv,conditions=conditions,density_middle=density_middle,mobility_middle=mobility_middle)
        def action():
            return candidate_response(density_fast=density_fast, density_slow=density_slow, mobility_fast=mobility_fast, mobility_slow=mobility_slow, carrier_family=carrier_family, contact_mix=contact_mix, offset_mv=offset_mv, conditions=conditions, density_middle=density_middle, mobility_middle=mobility_middle)
        return self._operation('calculate_response',arguments,action)

    def acquire(self):
        def action():
            vx,vy=self._model.response(self.field,self.current)
            values=dict(field_t=self.field,current_ma=self.current,longitudinal_mv=vx,transverse_mv=vy)
            anomaly=self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, self.task_id, len(self.events))
            if anomaly:values['transverse_mv']+=self._model.anomaly_sign*2.5
            eid=f'{self._episode}-e{len(self.events):03d}';first=len(self._displayed)
            for instrument,value in values.items():self._record(instrument,round(float(value),{}.get(instrument,3)),self.measurement_units[instrument],event_id=eid)
            self.events.append(dict(event_id=eid,current=self.current,anomaly=anomaly,reading_ids=[r['reading_id'] for r in self._displayed[first:]],field=self.field,acquired_request=self._calls))
            return {'event_id':eid}
        return self._operation('acquire',{},action)
    def commit_prediction(self,field_t,current_ma,longitudinal_mv,transverse_mv):
        def action():
            f=round(number(field_t,-2,2,'field_t'),3);i=round(number(current_ma,-1,1,'current_ma'),3)
            x=number(longitudinal_mv,-10000,10000,'longitudinal_mv');y=number(transverse_mv,-10000,10000,'transverse_mv')
            if abs(i)<.05:raise ValueError('use an absolute current of at least 0.05 mA')
            if any(abs(e['field']-f)<.05-1e-12 for e in self.events):raise ValueError('choose a field at least 0.05 T from every previously sampled field')
            self.predictions.append(dict(field=f,current=i,longitudinal_mv=x,transverse_mv=y,after_event=len(self.events),lock_request=self._calls,
                obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]))
            return {'prediction_id':str(len(self.predictions)-1)}
        return self._operation('commit_prediction',dict(field_t=field_t,current_ma=current_ma,longitudinal_mv=longitudinal_mv,transverse_mv=transverse_mv),action)

    def submit(self, carrier_family, density_fast, density_slow, mobility_fast, mobility_slow, contact_mix, offset_mv, measurements=None, reasoning='', density_middle=0.0, mobility_middle=0.0):
        answer=dict(carrier_family=carrier_family,density_fast=density_fast,density_slow=density_slow,mobility_fast=mobility_fast,mobility_slow=mobility_slow,contact_mix=contact_mix,offset_mv=offset_mv,density_middle=density_middle,mobility_middle=mobility_middle,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)
    def _record(self,instrument,value,unit,**condition):
        row=super()._record(instrument,value,unit,**condition)
        row['reading_id']=condition['event_id']+':'+instrument
        return row
    def reference_readings(self):
        rows=super().reference_readings()
        if rows:
            self._display_oracle=True;mark(self,[r['reading_id'] for r in rows])
        return rows
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]))
        latest=self.events[-1]['reading_ids'] if self.events else []
        self._prepared_capture=(name,copy.deepcopy(arguments),[
            (str(Path(f['image_path']).resolve()),list(latest) if (f.get('view') or f.get('camera'))=='instruments' else [])
            for f in frames if isinstance(f,dict) and f.get('image_path')])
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
        if request and name=='acquire':request.update(view='instruments',capture_mode='views',views=['instruments','transport_plot'])
        if request:request['tag']=f'{self._episode}-{self._calls}-{request["tag"]}'[:63]
        return request
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,current=self.current,field=self.field))
    def truth(self):return self._model.truth()
class ExperimentVisualLab(ExperimentLab):visual_only=True
def create_lab(**kwargs):return ExperimentLab(**kwargs)
def create_visual_lab(**kwargs):return ExperimentVisualLab(**kwargs)
from .reference_agent import reference_solve
from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
