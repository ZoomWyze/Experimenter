from phybench.core.sparse_observation import sparse_fault
from phybench.robot_free.calculator import CalculationTools
from phybench.robot_free.user_arithmetic import UserArithmetic
from .calculation import candidate_response, array_values
import copy,secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import received,mark
from phybench.robot_free.measured_lab import MeasuredLab,number
from .physics import ResistivityModel,resistance
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview', 'electrode_layout', 'instruments', 'sounding_plot')
class ExperimentLab(UserArithmetic, OutcomeLabMixin, CalculationTools, MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('voltage_mv',))

    accepts_equivalent_observation_ids = True
    difficulties = ("L1", "L2", "L3", "L4")
    candidate_response = staticmethod(candidate_response)
    task_id='resistivity_interface_identification';views=VISUAL_VIEWS;instrument_views=('instruments',)
    operations=('calculate', 'calculate_candidates', 'select_array', 'set_current', 'acquire', 'calculate_response', 'commit_prediction')
    measurement_units={'center_m': 'm', 'spacing_m': 'm', 'current_ma': 'mA', 'voltage_mv': 'mV'}
    measurement_views={k:'instruments' for k in measurement_units}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=ResistivityModel(self.seed,self.difficulty)
        self.events=[];self.predictions=[];self.current=0.2
        self.center=0.;self.spacing=4.
        self._episode=secrets.token_hex(12);self._evidence_receipts=set();self._queued_visual_receipts=set()
    def _reference_calculate_response(self, **kwargs):
        from .physics import resistance
        arrays = kwargs.pop('arrays')
        return {'success': True, 'observation': {'synthetic_responses': [
            {'transfer_ohm': resistance(row['center_m'], row['spacing_m'], **kwargs)}
            for row in arrays]}}

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def _record(self,*args,**kwargs):
        row=super()._record(*args,**kwargs);row['reading_id']=self._episode+':'+row['reading_id'];return row
    def set_current(self,current_ma):
        def action():
            v=round(number(current_ma,-1,1,'current_ma'),3)
            if abs(v)<.05:raise ValueError('use an absolute current of at least 0.05 mA')
            self.current=v;return {'current_setpoint_ma':v}
        return self._operation('set_current',{'current_ma':current_ma},action)
    array_values = staticmethod(array_values)
    def select_array(self,center_m,spacing_m):
        def action():
            c,a=self.array_values(center_m,spacing_m);self.center=c;self.spacing=a
            return {'electrode_coordinates_m':[c-1.5*a,c-.5*a,c+.5*a,c+1.5*a]}
        return self._operation('select_array',dict(center_m=center_m,spacing_m=spacing_m),action)

    def calculate_response(self,rho_upper,rho_lower,depth_m,dip_deg,arrays):
        """Counterfactual forward calculation only; no specimen or event access."""
        def action():
            return candidate_response(rho_upper=rho_upper, rho_lower=rho_lower, depth_m=depth_m, dip_deg=dip_deg, arrays=arrays)
        return self._operation('calculate_response',dict(rho_upper=rho_upper,rho_lower=rho_lower,depth_m=depth_m,dip_deg=dip_deg,arrays=arrays),action)

    def acquire(self):
        def action():
            v=self._model.response(self.center,self.spacing,self.current)
            values=dict(center_m=self.center,spacing_m=self.spacing,current_ma=self.current,voltage_mv=v)
            anomaly=self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, self.task_id, len(self.events))
            if anomaly:values['voltage_mv']+=self._model.anomaly_sign*.35
            eid=f'{self._episode}:event-{len(self.events)}';first=len(self._displayed)
            for instrument,value in values.items():self._record(instrument,round(float(value),{}.get(instrument,3)),self.measurement_units[instrument],event_id=eid)
            self.events.append(dict(event_id=eid,current=self.current,anomaly=anomaly,acquired_request=self._calls,reading_ids=[r['reading_id'] for r in self._displayed[first:]],center=self.center,spacing=self.spacing))
            return {'event_id':eid}
        return self._operation('acquire',{},action)
    def commit_prediction(self,center_m,spacing_m,current_ma,voltage_mv):
        def action():
            c,a=self.array_values(center_m,spacing_m);i=round(number(current_ma,-1,1,'current_ma'),3);v=number(voltage_mv,-10000,10000,'voltage_mv')
            if abs(i)<.05:raise ValueError('use an absolute current of at least 0.05 mA')
            if any(e['center']==c and e['spacing']==a for e in self.events):raise ValueError('predict an unmeasured electrode geometry')
            self.predictions.append(dict(center=c,spacing=a,current=i,voltage_mv=v,after_event=len(self.events),lock_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]))
            return {'prediction_id':str(len(self.predictions)-1)}
        return self._operation('commit_prediction',dict(center_m=center_m,spacing_m=spacing_m,current_ma=current_ma,voltage_mv=voltage_mv),action)

    def submit(self, model_class, rho_upper, rho_lower, depth_m, dip_deg, offset_mv, measurements=None, reasoning=''):
        answer=dict(model_class=model_class,rho_upper=rho_upper,rho_lower=rho_lower,depth_m=depth_m,dip_deg=dip_deg,offset_mv=offset_mv,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return dict(submitted=True)
        return self._operation('submit',answer,action)
    def reference_readings(self):raise ValueError('CPU display tests must explicitly use privileged_reference_readings')
    def privileged_reference_readings(self):
        rows=copy.deepcopy(self._displayed);self._display_oracle=True;mark(self,[r['reading_id'] for r in rows]);return rows
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]));ids=list(self.events[-1]['reading_ids']) if self.events else []
        self._prepared_capture=(name,copy.deepcopy(arguments),[(str(Path(f['image_path']).resolve()),list(ids) if (f.get('view') or f.get('camera'))=='instruments' else []) for f in frames if isinstance(f,dict) and f.get('image_path')])
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')};self._queued_visual_receipts.update(i for path,ids in pending[2] if path in paths for i in ids)
    def on_model_inputs_delivered(self):
        if self._submitted_answer is None:mark(self,self._queued_visual_receipts)
        self._queued_visual_receipts=set()
    def capture_request(self,name,arguments,result):
        if not self.visual_only or not result.get('success') or name not in ('acquire','observe'):return None
        return dict(view='instruments' if name=='acquire' else arguments.get('view','overview'),capture_mode='single',tag=f'{self._episode}-{self._calls}-{arguments.get("tag",name)}'[:63])
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,current=self.current,center=self.center,spacing=self.spacing))
    def truth(self):return self._model.truth()
class ExperimentVisualLab(ExperimentLab):visual_only=True
def create_lab(**kwargs):return ExperimentLab(**kwargs)
def create_visual_lab(**kwargs):return ExperimentVisualLab(**kwargs)
from .reference_agent import reference_solve
from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
