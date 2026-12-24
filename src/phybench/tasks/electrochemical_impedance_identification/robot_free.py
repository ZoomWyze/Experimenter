"""Single-frequency acquisitions, independent settling and immutable display records."""
from phybench.core.sparse_observation import sparse_fault
import copy
import secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin,require_numbers
from phybench.robot_free.evidence_receipts import received,mark,delivered_views
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import ImpedanceModel
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview','electrode_cell','nyquist_plot','bode_plot','impedance_meter','instruments')
class ImpedanceLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('z_real',))

    difficulties = ("L1", "L2", "L3", "L4")
    task_id='electrochemical_impedance_identification';views=VISUAL_VIEWS
    instrument_views=('impedance_meter','nyquist_plot')
    operations=('connect_standard','load_cell','set_frequency','set_amplitude','acquire','commit_prediction')
    measurement_units={'frequency_hz':'Hz','z_real':'ohm','z_imag':'ohm'}
    measurement_views={k:'impedance_meter' for k in measurement_units}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=ImpedanceModel(self.seed,self.difficulty)
        self._episode=secrets.token_hex(4);self._evidence_receipts=set();self.events=[];self.predictions=[];self.frequency=100.;self.amplitude=5.;self.connection=None;self.elapsed=0.;self._sample_count=0
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self, {"tools":["help","state_hypothesis",*getattr(self,"operations",()),"observe" if self.visual_only else "read_instruments","submit"]})
    def connect_standard(self):
        def action():self.connection='standard';return {'connection':'certified 100 ohm resistor'}
        return self._operation('connect_standard',{},action)
    def load_cell(self):
        def action():self.connection='cell';return {'connection':'unknown electrode cell'}
        return self._operation('load_cell',{},action)
    def set_frequency(self,frequency_hz):
        def action():
            self.frequency=round(number(frequency_hz,.01,10000,'frequency_hz'),4)
            return {'frequency_setpoint_hz':self.frequency}
        return self._operation('set_frequency',{'frequency_hz':frequency_hz},action)
    def set_amplitude(self,amplitude_mv):
        def action():
            self.amplitude=round(number(amplitude_mv,5,10,'amplitude_mv'),2)
            return {'excitation_setpoint_mv':self.amplitude}
        return self._operation('set_amplitude',{'amplitude_mv':amplitude_mv},action)
    def acquire(self,cycles=3):
        def action():
            n=number(cycles,3,10,'cycles')
            if n!=int(n):raise ValueError('cycles must be an integer')
            if self.connection is None:raise ValueError('connect a reference or cell first')
            z=complex(100,0) if self.connection=='standard' else complex(self._model.response(self.frequency))
            anomaly=self.connection=='cell' and self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, self.task_id, self._sample_count)
            if anomaly:z+=self._model.anomaly_sign*18.
            eid=f'{self._episode}-e{len(self.events):03d}';first=len(self._displayed)
            for instrument,value,unit,digits in [('frequency_hz',self.frequency,'Hz',4),('z_real',z.real,'ohm',1),('z_imag',z.imag,'ohm',1)]:
                self._record(instrument,round(value,digits),unit,event_id=eid)
            self.elapsed+=(5+n)/self.frequency
            self.events.append(dict(event_id=eid,kind=self.connection,frequency=self.frequency,amplitude=self.amplitude,
                elapsed_s=round(self.elapsed,1),anomaly=anomaly,reading_ids=[r['reading_id'] for r in self._displayed[first:]]))
            if self.connection=='cell':self._sample_count+=1
            return {'event_id':eid,'elapsed_s':round(self.elapsed,1)}
        return self._operation('acquire',{'cycles':cycles},action)
    def commit_prediction(self,frequency_hz,z_real,z_imag):
        def action():
            problem=require_numbers(dict(frequency_hz=frequency_hz,z_real=z_real,z_imag=z_imag),('frequency_hz','z_real','z_imag'))
            if problem:raise ValueError(problem)
            f=round(number(frequency_hz,.01,10000,'frequency_hz'),4)
            real=number(z_real,-10000,10000,'z_real');imag=number(z_imag,-10000,10000,'z_imag')
            if self.predictions and self.predictions[-1]['after_event']==len(self.events):raise ValueError('acquire the pending target before revising')
            if any(e['kind']=='cell' and max(e['frequency'],f)/min(e['frequency'],f)<1.25-1e-10 for e in self.events):raise ValueError('target frequency must differ by a factor of at least 1.25 from every previous cell frequency')
            self.predictions.append(dict(frequency=f,z_real=real,z_imag=imag,after_event=len(self.events),amplitude=self.amplitude,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]))
            return {'prediction_id':str(len(self.predictions)-1),'amplitude_mv':self.amplitude}
        return self._operation('commit_prediction',dict(frequency_hz=frequency_hz,z_real=z_real,z_imag=z_imag),action)
    def submit(self, model_class, rs, rct, capacitance_uf, sigma, tau, measurements=None, reasoning=''):
        answer=dict(model_class=model_class,rs=rs,rct=rct,capacitance_uf=capacitance_uf,sigma=sigma,tau=tau,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return {'submitted':True}
        return self._operation('submit',answer,action)
    def _record(self,instrument,value,unit,**condition):
        row=super()._record(instrument,value,unit,**condition)
        row['reading_id']=condition['event_id']+':'+{'frequency_hz':'f','z_real':'r','z_imag':'i'}[instrument]
        return row
    def reference_readings(self):
        self._display_oracle=True;mark(self,[r['reading_id'] for r in self._displayed])
        return super().reference_readings()
    def _visible_ids(self,views):
        return list(self.events[-1]['reading_ids']) if self.events and 'impedance_meter' in views else []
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
        if request and name=='acquire':request.update(view='impedance_meter',capture_mode='views',views=['impedance_meter','nyquist_plot'])
        return request
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,connection=self.connection,frequency=self.frequency,amplitude=self.amplitude,elapsed_s=self.elapsed))
    def truth(self):return self._model.truth()
class ImpedanceVisualLab(ImpedanceLab):visual_only=True
def create_lab(**kwargs):return ImpedanceLab(**kwargs)
def create_visual_lab(**kwargs):return ImpedanceVisualLab(**kwargs)
from .reference_agent import reference_solve
from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
