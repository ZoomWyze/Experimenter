"""Public instrument operations for damped oscillator identification."""
from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault
import copy
import secrets
from phybench.core.outcomes import OutcomeLabMixin,require_numbers
from phybench.robot_free.evidence_receipts import delivered_views,mark,received
from pathlib import Path
from typing import Any
from phybench.robot_free.measured_lab import MeasuredLab, number
from .contract import PROMPT,HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT
from .model import DECAY_TIMES_S, DRIVE_RANGE_MM, FREQUENCY_RANGE_HZ, DampedOscillatorModel

VISUAL_VIEWS = ("overview", "instruments", "frequency_generator", "motion_sensor", "decay_plot", "response_plot", "decay_values")

class DampedOscillatorLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('response_amplitude_mm',))

    accepts_equivalent_observation_ids = True
    review_observation_fields = {
        "reading_id": ("reading_id",),
        "event_id": ("event_id",),
        "frequency_hz": ("frequency_hz",),
        "drive_amplitude_mm": ("drive_amplitude_mm",),
        "displayed_response_amplitude_mm": ("value",),
    }

    def canonical_measurement_observation(self, observation, quantity):
        if "displayed_response_amplitude_mm" in observation and quantity != "response_amplitude_mm":
            return None
        return super().canonical_measurement_observation(observation, quantity)

    difficulties = ("L1", "L2", "L3", "L4")
    task_id = "damped_oscillator_identification"
    views = VISUAL_VIEWS
    instrument_views = ("frequency_generator", "motion_sensor", "decay_plot", "response_plot", "decay_values")
    operations = ("set_drive_frequency", "set_drive_amplitude", "free_decay", "drive_sample", "commit_prediction")
    measurement_units = {"decay_time_s":"s", "decay_amplitude_mm":"mm", "frequency_hz":"Hz",
                         "drive_amplitude_mm":"mm", "response_amplitude_mm":"mm", "phase_deg":"deg"}
    measurement_views = {"decay_time_s":"decay_values", "decay_amplitude_mm":"decay_values",
                         "frequency_hz":"frequency_generator", "drive_amplitude_mm":"frequency_generator",
                         "response_amplitude_mm":"motion_sensor", "phase_deg":"motion_sensor"}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model = DampedOscillatorModel(seed=self.seed, difficulty=self.difficulty)
        self.frequency_hz, self.drive_amplitude_mm = 2.5, 0.20
        self.events: list[dict[str, Any]] = []
        self._prediction: dict[str, Any] | None = None
        self._anomaly_used = False
        self.predictions=[];self._episode=secrets.token_hex(6);self._evidence_receipts=set()

    def _record(self,*args,**kwargs):
        row=super()._record(*args,**kwargs);row['reading_id']=f'{self._episode}:{len(self._displayed)-1:03d}';return row
    def reference_readings(self):
        self._display_oracle=True;mark(self,[r['reading_id'] for r in self._displayed])
        return super().reference_readings()
    def on_capture_succeeded(self,name,arguments,observation):
        mark(self,self._visible_ids(delivered_views(observation)))
    def _visible_ids(self,views):
        identifiers=[]
        for kind in ('decay','drive'):
            event=next((e for e in reversed(self.events) if e['kind']==kind),None)
            if event:
                identifiers.extend(r['reading_id'] for r in self._displayed if r['reading_id'] in event['reading_ids'] and self.measurement_views[r['instrument']] in views)
        return identifiers
    def on_capture_prepared(self,name,arguments,observation):
        # Bind identities at capture time, before another batched acquisition.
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
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})

    def _set(self, name, value, low, high, attr, arg):
        def action():
            value_f = number(value, low, high, arg); setattr(self, attr, value_f); return {arg:value_f}
        return self._operation(name, {arg:value}, action)

    def set_drive_frequency(self, frequency_hz):
        return self._set("set_drive_frequency", frequency_hz, *FREQUENCY_RANGE_HZ, "frequency_hz", "frequency_hz")

    def set_drive_amplitude(self, amplitude_mm):
        return self._set("set_drive_amplitude", amplitude_mm, *DRIVE_RANGE_MM, "drive_amplitude_mm", "amplitude_mm")

    def free_decay(self, duration_s=0.8):
        def action():
            duration = number(duration_s, 0.8, 0.8, "duration_s")
            event_id = f"decay-{len(self.events)}"; values = self._model.decay(); first = len(self._displayed)
            for sample_index, (time_s, envelope) in enumerate(zip(DECAY_TIMES_S, values)):
                self._record("decay_time_s", time_s, "s", event_id=event_id, sample_index=sample_index)
                self._record("decay_amplitude_mm", envelope, "mm", event_id=event_id, sample_index=sample_index,
                             duration_s=duration)
            self.events.append({"event_id":event_id, "kind":"decay", "sequence":self._sequence, "duration_s":duration,
                                "reading_ids":[r["reading_id"] for r in self._displayed[first:]]})
            return {"event_id":event_id, "sample_count":len(values), "duration_s":duration}
        return self._operation("free_decay", {"duration_s":duration_s}, action)

    def drive_sample(self):
        def action():
            event_id = f"drive-{len(self.events)}"; amplitude, phase = self._model.displayed_response(self.frequency_hz, self.drive_amplitude_mm)
            anomaly = self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, self.task_id, sum(e["kind"] == "drive" for e in self.events))
            if anomaly: amplitude = round(amplitude + 0.16, 3); self._anomaly_used = True
            first = len(self._displayed); frequency = round(self.frequency_hz, 2); drive = round(self.drive_amplitude_mm, 3)
            self._record("frequency_hz", frequency, "Hz", event_id=event_id, drive_amplitude_mm=drive)
            self._record("drive_amplitude_mm", drive, "mm", event_id=event_id, frequency_hz=frequency)
            self._record("response_amplitude_mm", amplitude, "mm", event_id=event_id, frequency_hz=frequency,
                         drive_amplitude_mm=drive)
            self._record("phase_deg", phase, "deg", event_id=event_id, frequency_hz=frequency,
                         drive_amplitude_mm=drive)
            self.events.append({"event_id":event_id, "kind":"drive", "sequence":self._sequence, "frequency_hz":self.frequency_hz,
                                "drive_amplitude_mm":self.drive_amplitude_mm, "anomaly":anomaly,
                                "reading_ids":[r["reading_id"] for r in self._displayed[first:]]})
            return {"event_id":event_id, "frequency_hz":frequency, "drive_amplitude_mm":drive}
        return self._operation("drive_sample", {}, action)

    def commit_prediction(self, frequency_hz, amplitude_mm, drive_amplitude_mm=None):
        def action():
            supplied=dict(frequency_hz=frequency_hz,amplitude_mm=amplitude_mm)
            if drive_amplitude_mm is not None:supplied['drive_amplitude_mm']=drive_amplitude_mm
            problem=require_numbers(supplied,supplied)
            if problem:raise ValueError(problem)
            if self.predictions and self.predictions[-1]['after_event']==len(self.events):
                raise ValueError('acquire the pending target before revising')
            frequency=number(frequency_hz,*FREQUENCY_RANGE_HZ,'frequency_hz')
            amplitude=number(amplitude_mm,0.,50.,'amplitude_mm')
            drive=self.drive_amplitude_mm if drive_amplitude_mm is None else number(drive_amplitude_mm,*DRIVE_RANGE_MM,'drive_amplitude_mm')
            if any(abs(e['frequency_hz']-frequency)<.10-1e-10 for e in self.events if e['kind']=='drive'):
                raise ValueError('target frequency must be at least 0.10 Hz from every previous drive acquisition')
            self._prediction=dict(frequency_hz=frequency,amplitude_mm=amplitude,drive_amplitude_mm=drive,
                sequence=self._sequence,after_event=len(self.events),
                obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])])
            self.predictions.append(self._prediction)
            return dict(prediction_committed=True,frequency_hz=frequency,drive_amplitude_mm=drive,attempt=len(self.predictions))
        return self._operation('commit_prediction',dict(frequency_hz=frequency_hz,amplitude_mm=amplitude_mm,drive_amplitude_mm=drive_amplitude_mm),action)

    def submit(self, natural_frequency_hz, damping_ratio, model_family, measurements=None, reasoning='', *, feedthrough=0.0):
        answer=dict(natural_frequency_hz=natural_frequency_hz,damping_ratio=damping_ratio,
            model_family=model_family,measurements=measurements,reasoning=reasoning)
        answer['feedthrough'] = feedthrough
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return {'submitted':True}
        return self._operation('submit',answer,action)

    def scene_state(self):
        return {"frequency_hz":self.frequency_hz, "drive_amplitude_mm":self.drive_amplitude_mm,
                "events":copy.deepcopy(self.events), "displayed":copy.deepcopy(self._displayed),
                "prediction":copy.deepcopy(self._prediction)}

    def truth(self):
        return {**self._model.truth(), "anomaly_event":next((e["event_id"] for e in self.events if e.get("anomaly")), None)}

    @property
    def displayed(self):
        return copy.deepcopy(self._displayed)


class DampedOscillatorVisualLab(DampedOscillatorLab):
    visual_only = True

def create_lab(*, seed:int, output_dir:str|Path, difficulty:str|None=None):
    return DampedOscillatorLab(seed=seed, output_dir=output_dir, difficulty=difficulty)

def create_visual_lab(*, seed:int, output_dir:str|Path, difficulty:str|None=None):
    return DampedOscillatorVisualLab(seed=seed, output_dir=output_dir, difficulty=difficulty)


def reference_solve(lab, **options):
    from .result_reference import solve
    return solve(lab, **options)

from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
