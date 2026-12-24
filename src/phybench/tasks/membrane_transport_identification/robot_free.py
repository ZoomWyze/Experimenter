from phybench.core.sparse_observation import sparse_fault
from phybench.robot_free.calculator import CalculationTools
from phybench.robot_free.user_arithmetic import UserArithmetic
from .calculation import candidate_response, parameters, condition
"""Finite single-pass feed, independently identified coupons and timed collectors."""
import copy
import secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin,require_numbers
from phybench.robot_free.evidence_receipts import received,mark
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import Model,advance,LIMITS
from .contract import APPARATUS,HOLDOUT
from .evaluator import evaluate_episode
VISUAL_VIEWS=('overview','pressure_flow','chemistry_balance','response_plot','membrane_cell')
class ExperimentLab(UserArithmetic, CalculationTools, OutcomeLabMixin, MeasuredLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    difficulties = ("L1", "L2", "L3", "L4")
    candidate_response = staticmethod(candidate_response)
    task_id='membrane_transport_identification';views=VISUAL_VIEWS
    instrument_views=('pressure_flow','chemistry_balance')
    operations=('calculate', 'calculate_candidates', 'install_coupon','load_feed','set_pressure','set_crossflow','acquire','calculate_response','commit_prediction')
    measurement_units=dict(pressure='bar',feed_flow='mL/min',feed_conductivity='mS/cm',permeate_conductivity='mS/cm',collection_mass='g',collection_time='min')
    measurement_views={k:('pressure_flow' if k in ('pressure','feed_flow','feed_conductivity') else 'chemistry_balance') for k in measurement_units}
    def __init__(self,**kw):
        super().__init__(**kw);self._model=Model(self.seed,self.difficulty)
        self.coupon=0;self.bottles=0;self.feed=0.;self.remaining=0.;self.pressure=8.;self.crossflow=.1;self.elapsed=0.;self.z=0.;self.events=[];self.lock=None;self.consumed_ml=0.;self.predictions=[];self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def install_coupon(self):
        def action():
            if self.coupon>=14:raise ValueError('coupon inventory exhausted')
            self.coupon+=1;self.z=0.;self.elapsed=0.
            return dict(coupon=self.coupon)
        return self._operation('install_coupon',{},action)
    def load_feed(self,concentration):
        def action():
            c=number(concentration,0,50,'concentration')
            if self.bottles>=24:raise ValueError('bottle inventory exhausted')
            self.feed=c;self.remaining=600.;self.bottles+=1
            return dict(bottle=self.bottles,nominal_volume_ml=600.)
        return self._operation('load_feed',dict(concentration=concentration),action)
    def set_pressure(self,pressure):
        def action():self.pressure=number(pressure,4,20,'pressure')
        return self._operation('set_pressure',dict(pressure=pressure),action)
    def set_crossflow(self,crossflow):
        def action():self.crossflow=number(crossflow,.05,.3,'crossflow')
        return self._operation('set_crossflow',dict(crossflow=crossflow),action)
    def acquire(self,duration):
        def action():
            c=condition(self.pressure,self.crossflow,self.feed,duration)
            if self.coupon==0:raise ValueError('install coupon first')
            if len(self.events)>=24:raise ValueError('collection window inventory exhausted')
            use=900*c['crossflow']*c['duration']
            if use>self.remaining+1e-9:raise ValueError('insufficient feed; load a bottle')
            y,z=advance(self._model.parameters,self.z,**c);eid=len(self.events)
            values=[self.pressure,900*self.crossflow,.12*self.feed,y[1],y[0],c['duration']]
            if self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, self.task_id, eid):values[3]+=.18
            ids=[]
            for (inst,unit),v,digits in zip(self.measurement_units.items(),values,[2,1,3,3,3,2]):ids.append(self._record(inst,round(float(v),digits),unit,event=eid,event_id=f'{self._episode}-e{eid:03d}',coupon=self.coupon)['reading_id'])
            self.events.append(dict(index=eid,event_id=f'{self._episode}-e{eid:03d}',condition=c,coupon=self.coupon,start_time=self.elapsed,ids=ids,acquired_request=self._calls))
            self.elapsed+=c['duration'];self.z=z;self.remaining-=use;self.consumed_ml+=use
            return dict(event=eid,event_id=f'{self._episode}-e{eid:03d}',coupon=self.coupon)
        return self._operation('acquire',dict(duration=duration),action)
    def calculate_response(self,parameters,history):
        def action():
            return candidate_response(parameters=parameters, history=history)
        return self._operation('calculate_response',dict(parameters=parameters,history=history),action)
    def commit_prediction(self,mechanism,parameters,predictions,validation_conditions=None):
        def action():
            if mechanism not in ('stationary','history_dependent'):raise ValueError('invalid mechanism')
            if not isinstance(parameters,list) or any(require_numbers({'value':v},('value',)) for v in parameters):raise ValueError('parameters must be finite JSON numbers')
            p=globals()['parameters'](parameters)
            if (mechanism=='stationary')!=(p[3:]==[0.,0.]):raise ValueError('mechanism must agree with active or absent history parameters')
            if not isinstance(predictions,list) or len(predictions)!=4 or any(require_numbers({'value':v},('value',)) for v in predictions):raise ValueError('four finite JSON predictions required')
            pred=[number(v,0,100,'prediction') for v in predictions]
            history=HOLDOUT if validation_conditions is None else validation_conditions
            if not isinstance(history,list) or len(history)!=2:raise ValueError('two validation conditions required')
            history=[condition(**c) for c in history]
            if abs(history[0]['pressure']-history[1]['pressure'])<4:raise ValueError('validation pressure contrast must be at least 4 bar')
            if any(all(c[k]==e['condition'][k] for k in ('pressure','crossflow','feed')) for c in history for e in self.events):raise ValueError('validation combinations must be unmeasured')
            self.lock=dict(mechanism=mechanism,parameters=p,predictions=pred,event_count=len(self.events),lock_request=self._calls,
                obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])],validation_conditions=copy.deepcopy(history),coupon_at_lock=self.coupon)
            self.predictions.append(self.lock);return {'prediction_id':str(len(self.predictions)-1)}
        return self._operation('commit_prediction',dict(mechanism=mechanism,parameters=parameters,predictions=predictions,validation_conditions=validation_conditions),action)
    def submit(self, measurements=None, reasoning="", *, mechanism=None, parameters=None):
        answer = dict(measurements=measurements, reasoning=reasoning, mechanism=mechanism, parameters=parameters)
        def action():
            from .evaluator import submission_problem
            for key in ('mechanism', 'parameters'):
                if answer[key] is None and self.lock is not None:
                    answer[key] = copy.deepcopy(self.lock.get(key))
            problem = submission_problem(self, answer)
            if problem: raise ValueError(problem)
            self._submitted_answer = copy.deepcopy(answer)
            return {"submitted": True}
        return self._operation("submit", answer, action)
    def _record(self,instrument,value,unit,**condition):
        row=super()._record(instrument,value,unit,**condition);row['reading_id']=condition['event_id']+':'+instrument;return row
    def reference_readings(self):
        rows=super().reference_readings()
        if rows:self._display_oracle=True;mark(self,[r['reading_id'] for r in rows])
        return rows
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]));latest=self.events[-1]['ids'] if self.events else []
        self._prepared_capture=(name,copy.deepcopy(arguments),[(str(Path(f['image_path']).resolve()),[i for i in latest if self.measurement_views[next(r['instrument'] for r in self._displayed if r['reading_id']==i)]==(f.get('view') or f.get('camera'))]) for f in frames if isinstance(f,dict) and f.get('image_path')])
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
        if request and name=='acquire':request.update(view='pressure_flow',capture_mode='views',views=['pressure_flow','chemistry_balance','response_plot'])
        if request:request['tag']=f'{self._episode}-{self._calls}-{request["tag"]}'[:63]
        return request
    def truth(self):return self._model.truth()
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,coupon=self.coupon,feed=self.feed,pressure=self.pressure,crossflow=self.crossflow,remaining=self.remaining))
class VisualLab(ExperimentLab):visual_only=True
def create_lab(**kw):return ExperimentLab(**kw)
def create_visual_lab(**kw):return VisualLab(**kw)
def reference_solve(lab,alternative=False):
    from .reference import solve
    return solve(lab,alternative=alternative)
DEMO_SHOTS={'acquire':('pressure_flow','chemistry_balance','response_plot'),'install_coupon':('membrane_cell',)}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
