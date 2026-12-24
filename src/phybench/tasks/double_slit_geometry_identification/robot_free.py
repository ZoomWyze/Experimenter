"""Immutable optical display events and level-independent public operations."""
from __future__ import annotations
from phybench.core.sparse_observation import sparse_fault
import copy
import secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin, require_numbers
from phybench.robot_free.measured_lab import MeasuredLab, number
from phybench.robot_free.evidence_receipts import mark, received
from .contract import PROMPT, HELP, SUBMISSION_CONTRACT, PREDICTION_CONTRACT
from .model import DoubleSlitModel, SCREEN_DISTANCES_M, SCREEN_POSITIONS_MM, WAVELENGTHS_NM

VISUAL_VIEWS=("overview","instruments","laser","slit_plate","screen_scale","pattern","pattern_values_1","pattern_values_2","pattern_values_3")

def scale_separated(a, b, minimum):
    x=a['wavelength_nm']*a['distance_m']; y=b['wavelength_nm']*b['distance_m']
    return abs(x-y)/min(x,y)>=minimum-1e-10

def marked(value, choices, name):
    problem=require_numbers({name:value},[name])
    if problem: raise ValueError(problem)
    match=next((x for x in choices if abs(value-x)<1e-9),None)
    if match is None: raise ValueError('use one of the listed '+name+' settings')
    return match

class DoubleSlitLab(OutcomeLabMixin,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('intensity',), row_filter=lambda row, event: row['reading_id'] in self._changed_display_reading_ids)

    difficulties = ("L1", "L2", "L3", "L4")
    task_id="double_slit_geometry_identification"
    views=VISUAL_VIEWS
    instrument_views=("laser","slit_plate","screen_scale","pattern","pattern_values_1","pattern_values_2","pattern_values_3")
    operations=("set_wavelength","set_screen_distance","capture_pattern","commit_prediction")
    measurement_units={"wavelength_nm":"nm","screen_distance_m":"m","screen_position_mm":"mm","intensity":"relative"}
    measurement_views={"wavelength_nm":"laser","screen_distance_m":"screen_scale","screen_position_mm":"pattern","intensity":"pattern"}

    def __init__(self,**kwargs):
        super().__init__(**kwargs); self._model=DoubleSlitModel(seed=self.seed,difficulty=self.difficulty)
        self.wavelength_nm=500; self.distance_m=1.0; self.patterns=[]; self.events=self.patterns
        self._prediction=None; self.predictions=[]; self._anomaly_used=False
        self._episode=secrets.token_hex(4); self._evidence_receipts=set()
        self._changed_display_reading_ids=set()

    def _record(self,instrument,value,unit,**condition):
        row=super()._record(instrument,value,unit,**condition)
        suffix={'wavelength_nm':'w','screen_distance_m':'D'}.get(instrument)
        if suffix is None: suffix=('y' if instrument=='screen_position_mm' else 'I')+f"{condition['sample_index']:02d}"
        row['reading_id']=condition['event_id']+':'+suffix
        return row

    def _public_rows(self,rows):
        if self.visual_only:
            return [{k:v for k,v in row.items() if k not in ('value','position_mm')} for row in rows]
        return copy.deepcopy(rows)

    def reference_readings(self):
        self._display_oracle=True; mark(self,[r['reading_id'] for r in self._displayed])
        return super().reference_readings()

    def _visible_ids(self,views):
        if not self.patterns: return []
        event=self.patterns[-1]; identifiers=[]
        for r in self._displayed:
            if r['event_id']!=event['event_id']: continue
            instrument=r['instrument']
            if instrument in ('wavelength_nm','screen_distance_m'):
                visible=self.measurement_views[instrument] in views
            else: visible=f"pattern_values_{r['sample_index']//27+1}" in views
            if visible: identifiers.append(r['reading_id'])
        return identifiers

    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]))
        self._prepared_capture=(name,copy.deepcopy(arguments),[
            (str(Path(f['image_path']).resolve()),self._visible_ids({f.get('view') or f.get('camera')}))
            for f in frames if isinstance(f,dict) and f.get('image_path')])

    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None); self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments: return
        selected={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')}
        if not hasattr(self,'_queued_visual_receipts'): self._queued_visual_receipts=set()
        self._queued_visual_receipts.update(i for path,ids in pending[2] if path in selected for i in ids)

    def on_model_inputs_delivered(self):
        mark(self,getattr(self,'_queued_visual_receipts',set())); self._queued_visual_receipts=set()

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})

    def set_wavelength(self,wavelength_nm):
        def action():
            self.wavelength_nm=marked(wavelength_nm,WAVELENGTHS_NM,'wavelength_nm')
            return {'wavelength_nm':self.wavelength_nm}
        return self._operation('set_wavelength',{'wavelength_nm':wavelength_nm},action)

    def set_screen_distance(self,distance_m):
        def action():
            self.distance_m=marked(distance_m,SCREEN_DISTANCES_M,'distance_m')
            return {'screen_distance_m':self.distance_m}
        return self._operation('set_screen_distance',{'distance_m':distance_m},action)

    def capture_pattern(self):
        def action():
            event_id=f'{self._episode}-p{len(self.patterns):03d}'; values=self._model.pattern(self.wavelength_nm,self.distance_m)
            clean_display=list(values)
            anomaly=self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, self.task_id, len(self.events))
            if anomaly:
                values[38:43]=[min(1.0,round(v+.18,3)) for v in values[38:43]]; self._anomaly_used=True
            first=len(self._displayed)
            self._record('wavelength_nm',self.wavelength_nm,'nm',event_id=event_id)
            self._record('screen_distance_m',self.distance_m,'m',event_id=event_id)
            for index,(position,intensity) in enumerate(zip(SCREEN_POSITIONS_MM,values)):
                self._record('screen_position_mm',position,'mm',event_id=event_id,sample_index=index)
                row=self._record('intensity',intensity,'relative',event_id=event_id,sample_index=index,position_mm=position)
                if intensity!=clean_display[index]:self._changed_display_reading_ids.add(row['reading_id'])
            self.patterns.append(dict(event_id=event_id,sequence=self._sequence,wavelength_nm=self.wavelength_nm,distance_m=self.distance_m,
                anomaly=anomaly,reading_ids=[r['reading_id'] for r in self._displayed[first:]]))
            return dict(event_id=event_id,sample_count=len(values),wavelength_nm=self.wavelength_nm,screen_distance_m=self.distance_m)
        return self._operation('capture_pattern',{},action)

    def commit_prediction(self,wavelength_nm,distance_m,position_mm,intensity):
        def action():
            problem=require_numbers(dict(position_mm=position_mm,intensity=intensity),['position_mm','intensity'])
            if problem: raise ValueError(problem)
            wavelength=marked(wavelength_nm,WAVELENGTHS_NM,'wavelength_nm'); distance=marked(distance_m,SCREEN_DISTANCES_M,'distance_m')
            position=marked(position_mm,SCREEN_POSITIONS_MM,'position_mm'); predicted=number(intensity,0,1,'intensity')
            if abs(position)<.6-1e-10: raise ValueError('prediction must use abs(position_mm)>=0.6')
            if self.predictions and self.predictions[-1]['after_event']==len(self.patterns):
                raise ValueError('acquire the pending target before revising')
            target=dict(wavelength_nm=wavelength,distance_m=distance)
            if any(not scale_separated(e,target,.05) for e in self.patterns):
                raise ValueError('target optical scale must differ by at least 5 percent from every previous capture')
            self._prediction=dict(**target,position_mm=position,intensity=predicted,sequence=self._sequence,
                after_event=len(self.patterns),obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])])
            self.predictions.append(self._prediction)
            return dict(prediction_committed=True,**target,attempt=len(self.predictions))
        return self._operation('commit_prediction',dict(wavelength_nm=wavelength_nm,distance_m=distance_m,
            position_mm=position_mm,intensity=intensity),action)

    def submit(self, separation_mm, width_mm, missing_orders, measurements=None, reasoning='', *, phase_offset_rad=0.0):
        answer=dict(separation_mm=separation_mm,width_mm=width_mm,missing_orders=missing_orders,measurements=measurements,reasoning=reasoning)
        answer['phase_offset_rad'] = phase_offset_rad
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem: raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer); return {'submitted':True}
        return self._operation('submit',answer,action)

    def scene_state(self):
        return dict(wavelength_nm=self.wavelength_nm,distance_m=self.distance_m,patterns=copy.deepcopy(self.patterns),
            displayed=copy.deepcopy(self._displayed),prediction=copy.deepcopy(self._prediction))

    def truth(self): return self._model.truth()
    @property
    def displayed(self): return copy.deepcopy(self._displayed)

class DoubleSlitVisualLab(DoubleSlitLab):
    visual_only=True
    def capture_request(self,name,arguments,result):
        request=super().capture_request(name,arguments,result)
        if request and name=='capture_pattern':
            views=['laser','screen_scale','pattern_values_1','pattern_values_2','pattern_values_3']
            request.update(view=views[0],views=views,capture_mode='views')
        return request

def create_lab(*,seed:int,output_dir:str|Path,difficulty:str|None=None): return DoubleSlitLab(seed=seed,output_dir=output_dir,difficulty=difficulty)
def create_visual_lab(*,seed:int,output_dir:str|Path,difficulty:str|None=None): return DoubleSlitVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)
def reference_solve(lab, **options):
    from .result_reference import solve
    return solve(lab)

from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
