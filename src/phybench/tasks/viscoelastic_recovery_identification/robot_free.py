"""Atomic loading, elapsed-time and independent display acquisition."""
from phybench.core.sparse_observation import sparse_fault
import copy,secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import mark,received
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import RecoveryModel,AREA_MM2
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
VISUAL_VIEWS=('overview','specimen','displacement_gauge','response_plot','instruments')
class RecoveryLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('extension',))

    accepts_equivalent_observation_ids = True
    difficulties = ("L1", "L2", "L3", "L4")
    task_id='viscoelastic_recovery_identification';views=VISUAL_VIEWS;instrument_views=('displacement_gauge','response_plot')
    operations=('set_force','wait','replace_specimen','acquire','commit_prediction')
    measurement_units={'force':'N','time':'s','extension':'mm'}
    measurement_views={k:'displacement_gauge' for k in measurement_units}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=RecoveryModel(self.seed,self.difficulty);self.specimen=0;self.history=[];self.events=[];self.predictions=[];self.loaded_count=0;self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def set_force(self,force_n):
        def action():
            f=number(force_n,0,.6,'force_n');delta=f/AREA_MM2-self._model.stress
            if abs(delta)>1e-12:self.history.append((self._model.time,delta))
            self._model.set_stress(f/AREA_MM2)
            return dict(force_setting_n=f)
        return self._operation('set_force',dict(force_n=force_n),action)
    def wait(self,seconds):
        def action():
            dt=number(seconds,.1,180,'seconds')
            if self._model.time+dt>240:raise ValueError('specimen time limit is 240 s')
            self._model.advance(dt);return dict(elapsed_setting_s=dt)
        return self._operation('wait',dict(seconds=seconds),action)
    def replace_specimen(self):
        def action():
            if self.specimen>=4:raise ValueError('no rested specimens remain')
            self.specimen+=1;self.history=[];self._model.reset();return dict(specimen_id=self.specimen)
        return self._operation('replace_specimen',{},action)
    def acquire(self):
        def action():
            t=self._model.time;force=self._model.stress*AREA_MM2;eid=f'{self._episode}-e{len(self.events):03d}';start=len(self._displayed)
            anomaly=force>0 and sparse_fault(self.seed, self.task_id, self.loaded_count) and self.difficulty in ('L2', 'L4')
            if force>0:self.loaded_count+=1
            for instrument,value,unit,digits in [('force',force,'N',3),('time',t,'s',2),('extension',self._model.displacement+(.012 if anomaly else 0),'mm',4)]:
                self._record(instrument,round(value,digits),unit,event_id=eid,specimen_id=self.specimen)
            self.events.append(dict(event_id=eid,specimen=self.specimen,time=t,force=force,history=copy.deepcopy(self.history),anomaly=anomaly,acquired_request=self._calls,reading_ids=[r['reading_id'] for r in self._displayed[start:]]))
            return dict(event_id=eid,specimen_id=self.specimen)
        return self._operation('acquire',{},action)
    def commit_prediction(self,delay_s,extension_mm):
        def action():
            dt=number(delay_s,.1,180,'delay_s');value=number(extension_mm,-1,1,'extension_mm')
            from .inference import same_history
            target=dict(time=self._model.time+dt,history=copy.deepcopy(self.history))
            if any(same_history(target,e,check_time=False) and abs(e['time']-target['time'])<5.-1e-8 for e in self.events+self.predictions):raise ValueError('prediction age must be at least 5 s from acquired or locked ages with the same history')
            if self._model.time+dt>240:raise ValueError('specimen time limit is 240 s')
            self.predictions.append(dict(time=self._model.time+dt,specimen=self.specimen,history=copy.deepcopy(self.history),value=value,after_event=len(self.events),lock_request=self._calls,obtained_ids=[r["reading_id"] for r in self._displayed if received(self,r["reading_id"])]))
            return dict(prediction_locked=True)
        return self._operation('commit_prediction',dict(delay_s=delay_s,extension_mm=extension_mm),action)
    def submit(self, response_family, j0_per_mpa, j1_per_mpa, tau1_s, j2_per_mpa, tau2_s, fluidity_per_mpa_s, measurements=None, reasoning=''):
        answer=dict(response_family=response_family,j0_per_mpa=j0_per_mpa,j1_per_mpa=j1_per_mpa,tau1_s=tau1_s,j2_per_mpa=j2_per_mpa,tau2_s=tau2_s,fluidity_per_mpa_s=fluidity_per_mpa_s,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return dict(submitted=True)
        return self._operation('submit',answer,action)
    def _record(self,instrument,value,unit,**condition):
        row=dict(reading_id=f'{self._episode}-r{len(self._displayed):04d}',instrument=instrument,value=float(value),unit=unit,**condition);self._displayed.append(row);self._latest[instrument]=row;return row
    def reference_readings(self):raise ValueError('CPU tests must explicitly use privileged_reference_readings')
    def privileged_reference_readings(self):
        rows=copy.deepcopy(self._displayed);mark(self,[r['reading_id'] for r in rows]);return rows
    def on_capture_prepared(self,name,arguments,observation):
        ids=self.events[-1]['reading_ids'] if self.events else [];entries=[]
        for f in [observation]+list(observation.get('frames',[])):
            if f.get('image_path') and (f.get('view') or f.get('camera'))=='displacement_gauge':entries.append((str(Path(f['image_path']).resolve()),list(ids)))
        self._prepared_capture=(name,copy.deepcopy(arguments),entries)
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if not pending or pending[:2]!=(name,arguments):return
        paths={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')}
        self._queued_visual_receipts.update(i for path,ids in pending[2] if path in paths for i in ids)
    def on_model_inputs_delivered(self):mark(self,self._queued_visual_receipts);self._queued_visual_receipts.clear()
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,force=self._model.stress*AREA_MM2,extension=self._model.displacement,specimen=self.specimen))
    def truth(self):return self._model.truth()
class RecoveryVisualLab(RecoveryLab):visual_only=True
def create_lab(**kwargs):return RecoveryLab(**kwargs)
def create_visual_lab(**kwargs):return RecoveryVisualLab(**kwargs)
from .evaluator import evaluate_episode
from .reference_agent import reference_solve


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
