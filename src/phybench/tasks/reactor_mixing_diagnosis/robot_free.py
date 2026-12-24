"""Finite-volume operations; history persists and maintenance has physical effect."""
from phybench.robot_free.obtained_readings import ObtainedLab
import copy
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.measured_lab import MeasuredLab,number
from phybench.robot_free.user_arithmetic import UserArithmetic
from .model import Model,advance,VOLUMES,NOMINAL,MODULES
from .contract import PUBLIC
from .evaluator import evaluate_episode
VISUAL_VIEWS=('overview','reaction_trace','tracer_trace','readings','reactor')
class ReactorLab(UserArithmetic,ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id='reactor_mixing_diagnosis';views=VISUAL_VIEWS
    difficulties=('L1','L2','L3','L4')
    instrument_views=('reaction_trace','tracer_trace','readings')
    operations=('set_flow','set_feed','set_speed','drain_and_refill','inject_tracer','acquire','maintain','start_validation')
    measurement_units={'time_min':'min','unreacted':'mol/L','tracer':'mol/L'}
    measurement_views={k:'readings' for k in measurement_units}
    def __init__(self,*,seed,output_dir,difficulty=None):
        super().__init__(seed=seed,output_dir=output_dir,difficulty=difficulty)
        self._model=Model(seed,self.difficulty);self._config=self._model.config;self.state=np.zeros((3,4));self.flow=.4;self.feed=.6;self.speed=1.;self.time=0.
        self.events=[];self.actions=[];self.lock=None;self.repairs=[];self.validation=False;self.original_check=None;self.resets=0;self.waste=np.zeros(4);self.injections=0
    def public_setup(self):return copy.deepcopy(PUBLIC)
    def set_flow(self,l_min):
        def action():self.flow=number(l_min,.2,.8,'l_min')
        return self._operation('set_flow',{'l_min':l_min},action)
    def set_feed(self,mol_l):
        def action():self.feed=number(mol_l,0,1,'mol_l')
        return self._operation('set_feed',{'mol_l':mol_l},action)
    def set_speed(self,factor):
        def action():self.speed=number(factor,.5,2,'factor')
        return self._operation('set_speed',{'factor':factor},action)
    def drain_and_refill(self):
        def action():
            if self.resets>=7:raise ValueError('wash inventory exhausted')
            self.waste+=(self.state*VOLUMES[:,None]).sum(axis=0);self.state=np.zeros((3,4));self.resets+=1;self.time=0.;self.injections=0
            self.actions.append({'kind':'reset','validation':self.validation})
        return self._operation('drain_and_refill',{},action)
    def inject_tracer(self,concentration_mol_l=.1):
        def action():
            amount=number(concentration_mol_l,.05,.30,'concentration_mol_l')
            if self.injections>=1:raise ValueError('drain and refill before a fresh tracer pulse')
            self.state[:2,3]+=amount;self.injections+=1;self.actions.append({'kind':'inject','validation':self.validation})
        return self._operation('inject_tracer',dict(concentration_mol_l=concentration_mol_l),action)
    def acquire(self,minutes):
        def action():
            d=number(minutes,0,12,'minutes')
            if abs(d*50-round(d*50))>1e-7:raise ValueError('minutes must be a multiple of 0.02')
            condition=dict(flow=self.flow,feed=self.feed,speed=self.speed,duration=d)
            t,states,effluent=advance(self._model.current,self.state,**condition)
            initial=self.state.copy();index=len(self.events);ids=[]
            for j in range(3):
                for inst,value in [('time_min',round(float(self.time+t[j]),2)),('unreacted',float(effluent[j,0])),('tracer',float(effluent[j,3]))]:
                    if inst!='time_min':value=self._model.display(value,index,j,0 if inst=='unreacted' else 1)
                    row=self._record(inst,value,self.measurement_units[inst],event=index,point=j);ids.append(row['reading_id'])
            event=dict(index=index,condition=condition,ids=ids,validation=self.validation,from_water=bool(np.max(abs(initial[:,:3]))<1e-10),pulse=bool(np.allclose(initial[:,3],[.1,.1,0])),action_index=len(self.actions),time_start=self.time)
            self.events.append(event);self.actions.append(dict(kind='acquire',condition=condition,validation=self.validation,event=index))
            self.state=states[-1].copy();self.time+=d
            return {'event':index}
        return self._operation('acquire',{'minutes':minutes},action)
    def maintain(self,module):
        def action():
            if module not in MODULES:raise ValueError('unknown module')
            if self.validation or module in self.repairs:raise ValueError('each module may be maintained once before validation')
            self._model.current[MODULES.index(module)]=NOMINAL[MODULES.index(module)]
            if module=='circulation':self._model.current[3]=0.
            self.repairs.append(module)
        return self._operation('maintain',{'module':module},action)
    def start_validation(self):
        def action():
            if self.validation:raise ValueError('validation already started')
            self.validation=True
            self.validation_started=True
        return self._operation('start_validation',{},action)
    def submit(self,fault,reaction_rate,mixing_l_min,pocket_resistance_coefficients,measurements=None,reasoning=None):
        answer=dict(fault=fault,reaction_rate=reaction_rate,mixing_l_min=mixing_l_min,pocket_resistance_coefficients=pocket_resistance_coefficients,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)
    def truth(self):return {**self._model.truth(),'final_parameters':self._model.current.tolist()}
    def scene_state(self):return dict(displayed=copy.deepcopy(self._displayed),events=copy.deepcopy(self.events),flow=self.flow,feed=self.feed,speed=self.speed,repairs=list(self.repairs))
class ReactorVisualLab(ReactorLab):visual_only=True

def create_lab(*,seed,output_dir,difficulty=None):return ReactorLab(seed=seed,output_dir=output_dir,difficulty=difficulty)
def create_visual_lab(*,seed,output_dir,difficulty=None):return ReactorVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)

def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)
DEMO_SHOTS={'acquire':('reaction_trace','tracer_trace','readings'),'maintain':('reactor',)}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
