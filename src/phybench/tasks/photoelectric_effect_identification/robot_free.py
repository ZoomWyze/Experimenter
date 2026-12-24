"""One retarding-voltage setting per acquisition; no automatic cutoff solver."""
from __future__ import annotations
import copy,secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin,require_numbers
from phybench.robot_free.evidence_receipts import received,mark
from phybench.robot_free.measured_lab import MeasuredLab,number
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
from .model import PhotoelectricEffectModel,FREQUENCIES_HZ
VISUAL_VIEWS=("overview","light_source","voltmeter","ammeter")
class PhotoelectricEffectLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('photocurrent',))

    accepts_equivalent_observation_ids = True
    review_observation_fields = {"reading_id": ("reading_id",), "event_id": ("event_id",)}
    difficulties = ("L1", "L2", "L3", "L4")
    task_id="photoelectric_effect_identification"
    views=VISUAL_VIEWS
    instrument_views=("light_source","voltmeter","ammeter")
    operations=("set_frequency","set_intensity","apply_voltage","commit_prediction")
    measurement_units={"frequency_Hz":"x10^14 Hz","intensity":"relative","bias_V":"V","photocurrent":"nA"}
    measurement_views={"frequency_Hz":"light_source","intensity":"light_source","bias_V":"voltmeter","photocurrent":"ammeter"}
    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self._model=PhotoelectricEffectModel(seed=self.seed,difficulty=self.difficulty)
        self.frequency_Hz=FREQUENCIES_HZ[0];self.voltage_V=0.;self.intensity=1.;self.events=[];self.predictions=[];self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def set_frequency(self,frequency_Hz):
        def action():
            value=number(frequency_Hz,min(FREQUENCIES_HZ),max(FREQUENCIES_HZ),"frequency_Hz")
            f=min(FREQUENCIES_HZ,key=lambda f:abs(f-value))
            if abs(f-value)>1.: raise ValueError("select one of the listed frequencies")
            self.frequency_Hz=f
            return {"setpoint_Hz":f}
        return self._operation("set_frequency",{"frequency_Hz":frequency_Hz},action)
    def set_intensity(self,intensity):
        def action():
            value=round(number(intensity,.25,1.,'intensity'),2)
            self.intensity=value
            return {'setpoint':value}
        return self._operation('set_intensity',{'intensity':intensity},action)
    def commit_prediction(self,frequency_Hz,intensity,stopping_V):
        def action():
            if require_numbers(dict(frequency_Hz=frequency_Hz,intensity=intensity,stopping_V=stopping_V),('frequency_Hz','intensity','stopping_V')):raise ValueError('prediction fields must be finite JSON numbers')
            f=number(frequency_Hz,min(FREQUENCIES_HZ),max(FREQUENCIES_HZ),'frequency_Hz')
            if f not in FREQUENCIES_HZ:raise ValueError('select a listed frequency')
            i=round(number(intensity,.25,1.,'intensity'),2)
            v=number(stopping_V,0,3.6,'stopping_V')
            if any(e['frequency_Hz']==f and e['intensity']==i for e in self.events+self.predictions):
                raise ValueError('prediction requires an unmeasured, uncommitted condition')
            self.predictions.append(dict(frequency_Hz=f,intensity=i,stopping_V=v,after_event=len(self.events),lock_request=self._calls,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]))
            return {'prediction_id':str(len(self.predictions)-1)}
        return self._operation('commit_prediction',dict(frequency_Hz=frequency_Hz,intensity=intensity,stopping_V=stopping_V),action)
    def apply_voltage(self,voltage_V):
        def action():
            v=round(number(voltage_V,0.,3.6,"voltage_V"),2)
            eid=f"{self._episode}-e{len(self.events):03d}"; first=len(self._displayed)
            current=self._model.photocurrent(self.frequency_Hz,v,self.intensity)
            anomaly=(self.difficulty in ('L2', 'L4') and not any(e['anomaly'] for e in self.events)
                     and .020*self.intensity<=current<=.8*self.intensity)
            if anomaly: current=0.0
            self._record("frequency_Hz",self.frequency_Hz/1e14,"x10^14 Hz",event_id=eid)
            self._record('intensity',self.intensity,'relative',event_id=eid)
            self._record("bias_V",v,"V",event_id=eid)
            self._record("photocurrent",current,"nA",event_id=eid)
            self.voltage_V=v
            self.events.append({"event_id":eid,"frequency_Hz":self.frequency_Hz,"voltage_V":v,
                "intensity":self.intensity,"acquired_request":self._calls,"anomaly":anomaly,"current":current,"reading_ids":[r["reading_id"] for r in self._displayed[first:]]})
            return {"event_id":eid}
        return self._operation("apply_voltage",{"voltage_V":voltage_V},action)
    def _record(self,instrument,value,unit,**condition):
        row=dict(reading_id=f'{self._episode}-r{len(self._displayed):04d}',instrument=instrument,value=float(value),unit=unit,**condition)
        self._displayed.append(row);self._latest[instrument]=row;return row
    def read_instruments(self):
        def action():
            if self.visual_only:raise ValueError('use observe to read the current images')
            return dict(current=copy.deepcopy(self._displayed[-4:]))
        return self._operation('read_instruments',{},action)
    def reference_readings(self):raise ValueError('CPU tests must explicitly use privileged_reference_readings')
    def submit(self, h_over_e, phi_eV, model_class, measurements=None, reasoning='', space_charge=0.0):
        answer=dict(h_over_e=h_over_e,phi_eV=phi_eV,model_class=model_class,measurements=measurements,reasoning=reasoning,space_charge=space_charge)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return dict(submitted=True)
        return self._operation('submit',answer,action)
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]))
        self._prepared_capture=(name,copy.deepcopy(arguments),[(str(Path(f['image_path']).resolve()),[r['reading_id'] for r in self._displayed[-4:] if self.measurement_views[r['instrument']]==(f.get('view') or f.get('camera'))]) for f in frames if isinstance(f,dict) and f.get('image_path')])
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')};self._queued_visual_receipts.update(i for path,ids in pending[2] if path in paths for i in ids)
    def on_model_inputs_delivered(self):
        if self._submitted_answer is None:mark(self,self._queued_visual_receipts)
        self._queued_visual_receipts=set()
    def capture_request(self,name,arguments,result):
        if not self.visual_only or not result.get('success') or name not in ('apply_voltage','observe'):return None
        if name=='observe':views=[arguments.get('view','overview')]
        else:views=['light_source','voltmeter','ammeter']
        request=dict(view=views[0],capture_mode='single',tag=f'{self._episode}-{self._calls}-{arguments.get("tag",name)}'[:63])
        if len(views)>1:request.update(capture_mode='views',views=views)
        return request
    def scene_state(self):
        return {"frequency_Hz":self.frequency_Hz,"voltage_V":self.voltage_V,"intensity":self.intensity,"displayed":copy.deepcopy(self._displayed)}
    def truth(self): return self._model.truth()
class PhotoelectricEffectVisualLab(PhotoelectricEffectLab):
    visual_only=True
    def privileged_reference_readings(self):
        rows=copy.deepcopy(self._displayed[-4:]);self._display_oracle=True;mark(self,[r["reading_id"] for r in rows]);return rows
def create_lab(**kwargs): return PhotoelectricEffectLab(**kwargs)
def create_visual_lab(**kwargs): return PhotoelectricEffectVisualLab(**kwargs)
from .reference_agent import reference_solve
from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
