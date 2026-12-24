"""Shared displayed events, optional notes and frozen scientific submissions."""
from __future__ import annotations
import copy
from pathlib import Path
from phybench.robot_free.obtained_readings import ObtainedLab
from .model import BEAKER_VOLUME_ML,SOLUTION_COLORS,SOLUTIONS,STANDARDS,PhMeterFaultModel,MAX_MEASUREMENTS_PER_SOLUTION
from .contract import SCIENTIFIC_PROMPT,INSTRUMENT_HELP,SUBMIT_CONTRACT
from .evaluator import evaluate_episode
VISUAL_VIEWS=('overview','ph_meter','beaker','readout')
READOUT_VIEWS=('ph_meter','beaker')
class PhMeterFaultLab(ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id='ph_meter_fault';difficulties=('L1','L2','L3','L4')
    views=VISUAL_VIEWS;instrument_views=READOUT_VIEWS
    operations=('measure',)
    measurement_units={'ph':'pH'};measurement_views={'ph':'ph_meter'}
    def __init__(self,*,seed,output_dir,difficulty=None):
        super().__init__(seed=seed,output_dir=output_dir,difficulty=difficulty)
        self._model=PhMeterFaultModel(seed=seed,difficulty=self.difficulty)
        self._config=self._model.config;self._measurements=[]
    @property
    def measurements(self):return copy.deepcopy(self._measurements)
    def public_setup(self):
        return dict(goal=SCIENTIFIC_PROMPT,instrument_manual=INSTRUMENT_HELP,submission=SUBMIT_CONTRACT,
                    solutions={**STANDARDS,'sample':'unknown'},meter_resolution_ph=.01,
                    max_measurements_per_solution=MAX_MEASUREMENTS_PER_SOLUTION,maximum_tool_requests=200)
    def measure(self,solution):
        def action():
            if solution not in SOLUTIONS:raise ValueError('unknown solution')
            used=sum(r['solution']==solution for r in self._measurements)
            if used>=MAX_MEASUREMENTS_PER_SOLUTION:raise ValueError('fresh aliquot resource exhausted for this solution')
            index=len(self._measurements);value=self._model.display(solution,index)
            row=self._record('ph',value,'pH',solution=solution)
            self._measurements.append(dict(index=index,reading_id=row['reading_id'],sequence=self._sequence,
                                           solution=solution,repeat=used,ph_display=value))
        return self._operation('measure',dict(solution=solution),action)
    def read_meter(self):return self.read_instruments()
    def submit(self,fault_type,response_coefficients,corrected_sample_ph,measurements=None,reasoning=None):
        answer=dict(fault_type=fault_type,response_coefficients=response_coefficients,corrected_sample_ph=corrected_sample_ph,
                    measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)
    def scene_state(self) -> dict[str, Any]:
        if not self._measurements:
            return {"has_sample": False, "burette_level_ml": 0.0, "beaker_volume_ml": 0.0}
        row = self._measurements[-1]
        rgb, strength = SOLUTION_COLORS[row["solution"]]
        return {
            "has_sample": True,
            "sample_id": int(row["index"]),
            "addition": 0,
            "burette_level_ml": 0.0,
            "beaker_volume_ml": BEAKER_VOLUME_ML,
            "ph_display": float(row["ph_display"]),
            "indicator": None,
            "solution": row["solution"],
            "solution_rgb": list(rgb),
            "solution_strength": float(strength),
            "last_requested_ml": 0.0,
        }

    def truth(self) -> dict[str, Any]:
        return self._model.truth()

class PhMeterFaultVisualLab(PhMeterFaultLab):
    visual_only=True
    def capture_request(self,name,arguments,result):
        if not result.get('success'):return None
        if name=='measure':return dict(view='readout',views=list(READOUT_VIEWS),tag='measurement',capture_mode='views')
        if name=='observe':
            view=arguments.get('view','readout')
            if view=='readout':return dict(view=view,views=list(READOUT_VIEWS),tag='readout',capture_mode='views')
            return dict(view=view,tag='observation',capture_mode='single')
        return None
def create_lab(*,seed,output_dir,difficulty=None):return PhMeterFaultLab(seed=seed,output_dir=output_dir,difficulty=difficulty)
def create_visual_lab(*,seed,output_dir,difficulty=None):return PhMeterFaultVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)
def classify_fault(offset,slope):
    return 'offset_and_slope' if abs(offset)>.05 and abs(slope-1)>.03 else 'offset' if abs(offset)>.05 else 'slope' if abs(slope-1)>.03 else 'none'
def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)

from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
