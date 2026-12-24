"""Public coupled-assay operations; independent specimens and optional notes."""
from phybench.robot_free.obtained_readings import ObtainedLab
import copy
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import Model,progress,NOMINAL_REPORTER
from .contract import PUBLIC
from .evaluator import evaluate_episode
VISUAL_VIEWS=('overview','reaction_trace','readings','sample_rack')
class AssayLab(ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id='coupled_assay_diagnosis'
    accepts_equivalent_observation_ids = True
    difficulties=('L1','L2','L3','L4')
    views=VISUAL_VIEWS;instrument_views=('reaction_trace','readings')
    operations=('set_reporter','precondition_target','prepare_sample','start_assay','acquire','replace_reporter','start_validation')
    measurement_units={'time_s':'s','absorbance':'AU'}
    measurement_views={k:'readings' for k in measurement_units}
    def __init__(self,*,seed,output_dir,difficulty=None):
        super().__init__(seed=seed,output_dir=output_dir,difficulty=difficulty)
        self._model=Model(seed,self.difficulty);self._config=self._model.config;self.reporter_dose=1.;self.preincubation=0.
        self.sample=None;self.sample_counter=0;self.events=[];self.lock=None;self.repairs=[];self.validation=False;self.original_check=None
    def public_setup(self):return copy.deepcopy(PUBLIC)
    def set_reporter(self,dose):
        def action():self.reporter_dose=number(dose,.5,4,'dose')
        return self._operation('set_reporter',{'dose':dose},action)
    def precondition_target(self,seconds):
        def action():self.preincubation=number(seconds,0,120,'seconds')
        return self._operation('precondition_target',{'seconds':seconds},action)
    def prepare_sample(self,mode,concentration_mM):
        def action():
            if mode not in ('reaction','challenge'):raise ValueError('mode must be reaction or challenge')
            c=number(concentration_mM,.05,1,'concentration_mM')
            if self.sample_counter>=12:raise ValueError('sample inventory exhausted')
            self.sample_counter+=1
            self.sample=dict(mode=mode,concentration=c,reporter_dose=self.reporter_dose,preincubation=self.preincubation,sample_id=self.sample_counter,started=False,acquired=False)
            return {'sample_id':self.sample_counter}
        return self._operation('prepare_sample',dict(mode=mode,concentration_mM=concentration_mM),action)
    def start_assay(self,target_dose):
        def action():
            d=number(target_dose,.5,2,'target_dose')
            if not self.sample or self.sample['started']:raise ValueError('prepare a fresh sample before injection')
            self.sample.update(started=True,target_dose=d)
        return self._operation('start_assay',{'target_dose':target_dose},action)
    def acquire(self,duration_s,sample_times_s=None):
        def action():
            duration=number(duration_s,20,180,'duration_s')
            if abs(duration*2.5-round(duration*2.5))>1e-7:raise ValueError('duration_s must be a multiple of 0.4')
            times=None
            if sample_times_s is not None:
                if not isinstance(sample_times_s,list) or not 4<=len(sample_times_s)<=12:raise ValueError('sample_times_s requires 4..12 times')
                times=[number(t,0,duration,'sample time') for t in sample_times_s]
                if times[0]!=0 or times[-1]!=duration or any(b<=a for a,b in zip(times,times[1:])) or any(abs(t*10-round(t*10))>1e-7 for t in times):
                    raise ValueError('sample times must increase from 0 to duration in 0.1 s increments')
            if not self.sample or not self.sample['started'] or self.sample['acquired']:raise ValueError('start a fresh sample before acquisition')
            condition={k:self.sample[k] for k in ('mode','concentration','reporter_dose','preincubation','target_dose')};condition['duration']=duration
            if times is not None:condition['sample_times']=times
            t,y=progress(self._model.current,**condition)
            index=len(self.events);ids=[]
            for j,(tt,aa) in enumerate(zip(t,y[3])):
                a=self._model.display(float(aa),index,j,len(t))
                for inst,value in [('time_s',round(float(tt),1)),('absorbance',a)]:
                    row=self._record(inst,value,self.measurement_units[inst],event=index,sample_id=self.sample_counter,point=j)
                    ids.append(row['reading_id'])
            self.events.append(dict(index=index,condition=condition,ids=ids,validation=self.validation,sample_id=self.sample_counter))
            self.sample['acquired']=True
            return {'event':index,'sample_id':self.sample_counter}
        return self._operation('acquire',{'duration_s':duration_s,'sample_times_s':sample_times_s},action)
    def replace_reporter(self):
        def action():
            if self.repairs or self.validation:raise ValueError('one reporter replacement is available before validation')
            self._model.current[2:]=[NOMINAL_REPORTER,0.];self.repairs.append('reporter')
        return self._operation('replace_reporter',{},action)
    def start_validation(self):
        def action():
            if self.validation:raise ValueError('validation already started')
            self.validation=True;self.sample=None
        return self._operation('start_validation',{},action)
    def submit(self,reporter_state,activation,vmax,activation_s,reporter_rate_coefficients,measurements=None,reasoning=None,measurement_assessment=None):
        answer=dict(reporter_state=reporter_state,activation=activation,vmax=vmax,activation_s=activation_s,reporter_rate_coefficients=reporter_rate_coefficients,measurements=measurements,reasoning=reasoning,measurement_assessment=measurement_assessment)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)
    def truth(self):return self._model.truth()
    def scene_state(self):return dict(displayed=copy.deepcopy(self._displayed),events=copy.deepcopy(self.events),sample=copy.deepcopy(self.sample),repairs=list(self.repairs))
class AssayVisualLab(AssayLab):visual_only=True

def create_lab(*,seed,output_dir,difficulty=None):return AssayLab(seed=seed,output_dir=output_dir,difficulty=difficulty)
def create_visual_lab(*,seed,output_dir,difficulty=None):return AssayVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)

def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)
DEMO_SHOTS={'acquire':('reaction_trace','readings'),'replace_reporter':('sample_rack',)}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
