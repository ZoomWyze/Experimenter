"""Immutable steady-profile events, shared by numerical and visual tracks."""
from __future__ import annotations
import copy,secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import mark,received
from phybench.robot_free.measured_lab import MeasuredLab, number
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
from phybench.core.sparse_observation import sparse_fault
from .model import ThermalConductivityModel, POWER_RANGE_W, THERMOCOUPLE_POSITIONS_MM
VISUAL_VIEWS = ("overview", "heater", "thermocouple_array", "power_meter", "temperature_values", "temperature_values_2")
class ThermalConductivityLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('temperature_C',), row_filter=lambda row, event: row['reading_id'] in self._changed_display_reading_ids)

    difficulties = ("L1", "L2", "L3", "L4")
    task_id = "thermal_conductivity_identification"
    views = VISUAL_VIEWS
    instrument_views = ("power_meter", "temperature_values", "temperature_values_2")
    operations = ("set_power", "wait_steady", "commit_prediction")
    measurement_units = {"power_W":"W", "temperature_C":"degC"}
    measurement_views = {"power_W":"power_meter", "temperature_C":"temperature_values"}
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model = ThermalConductivityModel(seed=self.seed,difficulty=self.difficulty)
        self._power_W=0.; self._steady_state=False; self.events=[]; self.predictions=[];self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
        self._changed_display_reading_ids=set()
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def _record(self,instrument,value,unit,**condition):
        row=dict(reading_id=f'{self._episode}-r{len(self._displayed):04d}',instrument=instrument,value=float(value),unit=unit,**condition);self._displayed.append(row);self._latest[instrument]=row;return row
    def set_power(self,power_W):
        def action():
            p=number(power_W,*POWER_RANGE_W,"power_W")
            self._power_W=round(p,1); self._steady_state=False
            return {"setpoint_W":self._power_W}
        return self._operation("set_power",{"power_W":power_W},action)
    def wait_steady(self,seconds=600):
        def action():
            number(seconds,600,3600,"seconds")
            if not self._power_W: raise ValueError("set power before waiting")
            eid=f"{self._episode}-e{len(self.events):03d}"; first=len(self._displayed)
            temps=self._model.temperature_profile(self._power_W)
            clean_display=[round(t,1) for t in temps]
            anomaly=self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, 'thermal', len(self.events))
            # A transient acquisition gain preserves an apparently plausible profile.
            # Cross-power consistency, not a conspicuous isolated point, detects it.
            if anomaly: temps=[20.+(t-20.)*self._model.anomaly_gain for t in temps]
            self._record("power_W",self._power_W,"W",event_id=eid)
            for x,t,clean in zip(THERMOCOUPLE_POSITIONS_MM,temps,clean_display):
                row=self._record("temperature_C",round(t,1),"degC",event_id=eid,position_mm=x)
                if row['value']!=clean:self._changed_display_reading_ids.add(row['reading_id'])
            self.events.append({"event_id":eid,"kind":"steady_state","power_W":self._power_W,
                "anomaly":anomaly,"acquired_request":self._calls,"reading_ids":[r["reading_id"] for r in self._displayed[first:]]})
            self._steady_state=True
            return {"event_id":eid}
        return self._operation("wait_steady",{"seconds":seconds},action)
    def commit_prediction(self,power_W,temperatures_C):
        def action():
            p=round(number(power_W,5,15,'power_W'),1)
            if not isinstance(temperatures_C,list) or len(temperatures_C)!=5:raise ValueError('provide five predicted temperatures')
            values=[number(t,0,150,'temperature_C') for t in temperatures_C]
            if any(e['power_W']==p for e in self.events) or any(e['power_W']==p for e in self.predictions):
                raise ValueError('prediction requires an unmeasured, uncommitted power')
            self.predictions.append({'power_W':p,'temperatures_C':values,'after_event':len(self.events),'lock_request':self._calls,'obtained_ids':[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]})
            return {'prediction_id':str(len(self.predictions)-1)}
        return self._operation('commit_prediction',dict(power_W=power_W,temperatures_C=temperatures_C),action)
    def submit(self, model_class, measurements=None, reasoning='', kappa=None, kappa_1=None, kappa_2=None, alpha=None):
        answer=dict(model_class=model_class,measurements=measurements,reasoning=reasoning,kappa=kappa,kappa_1=kappa_1,kappa_2=kappa_2,alpha=alpha)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return dict(submitted=True)
        return self._operation('submit',answer,action)
    def read_instruments(self):
        def action():
            if self.visual_only:raise ValueError('use observe to read the current profile')
            return dict(current=copy.deepcopy(self._displayed[-6:] if self.events else []))
        return self._operation('read_instruments',{},action)
    def reference_readings(self):raise ValueError('CPU tests must explicitly use privileged_reference_readings')
    def privileged_reference_readings(self):
        rows=copy.deepcopy(self._displayed);mark(self,[r['reading_id'] for r in rows]);return rows
    def scene_state(self):
        return {"power_W":self._power_W,"steady_state":self._steady_state,
                "displayed":copy.deepcopy(self._displayed),"events":copy.deepcopy(self.events)}
    def capture_request(self,name,arguments,result):
        if not self.visual_only or not result.get('success') or name not in ('wait_steady','observe'):return None
        view=arguments.get('view','overview') if name=='observe' else 'instruments'
        request=dict(view=view,tag=f'{self._episode}-{self._calls}-{arguments.get("tag",name)}'[:63],capture_mode='single')
        if view=='instruments':request.update(view='power_meter',capture_mode='views',views=list(self.instrument_views))
        return request
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]));ids=self.events[-1]['reading_ids'] if self.events else [];entries=[]
        for f in frames:
            if not isinstance(f,dict) or not f.get('image_path'):continue
            view=f.get('view') or f.get('camera');shown=ids[:1] if view=='power_meter' else ids[1:4] if view=='temperature_values' else ids[4:6] if view=='temperature_values_2' else []
            entries.append((str(Path(f['image_path']).resolve()),list(shown)))
        self._prepared_capture=(name,copy.deepcopy(arguments),entries)
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')};self._queued_visual_receipts.update(i for path,ids in pending[2] if path in paths for i in ids)
    def on_model_inputs_delivered(self):mark(self,self._queued_visual_receipts);self._queued_visual_receipts.clear()
    def truth(self): return self._model.truth()
class ThermalConductivityVisualLab(ThermalConductivityLab):
    visual_only=True

def create_lab(**kwargs): return ThermalConductivityLab(**kwargs)
def create_visual_lab(**kwargs): return ThermalConductivityVisualLab(**kwargs)
from .reference_agent import reference_solve
from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
