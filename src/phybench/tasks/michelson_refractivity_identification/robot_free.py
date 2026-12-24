from __future__ import annotations
import math
from phybench.agent.protocol import ToolResult
from phybench.robot_free.lab import SAFE_TAG, RobotFreeLab
from .model import MichelsonRefractivityIdentificationModel
from .contract import PROMPT, TOLERANCES, PRESSURE_RANGE, public_reading
from .evaluator import evaluate_episode
VISUAL_VIEWS = ("overview", "pressure_gauge", "temperature_meter", "fringe_screen")
import copy,secrets
from pathlib import Path
from phybench.core.outcomes import OutcomeLabMixin,require_numbers
from phybench.robot_free.measured_lab import number
from phybench.robot_free.evidence_receipts import received,mark
from .contract import HELP,SUBMISSION_CONTRACT,PREDICTION_CONTRACT

class MichelsonLab(OutcomeLabMixin,RobotFreeLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id='michelson_refractivity_identification';visual_only=False
    def __init__(self,*,seed,output_dir,difficulty=None):
        super().__init__(seed=seed,output_dir=output_dir);self._model=MichelsonRefractivityIdentificationModel(seed=seed,difficulty=difficulty)
        self._displayed=[];self._pressure=80.;self._direction='up';self.predictions=[];self._episode=secrets.token_hex(8);self._evidence_receipts=set();self._queued_visual_receipts=set()
    @property
    def _calls(self):return sum(e['type']=='tool_call' for e in self._transcript)
    @property
    def difficulty(self):return self._model.difficulty
    @property
    def displayed(self):return copy.deepcopy(self._displayed)
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})
    def _op(self,name,args,fn):
        self._call(name,args)
        if self._calls>200:return self._result(name,ToolResult(False,'the experiment tool budget is exhausted'))
        try:return self._result(name,ToolResult(True,'operation completed',fn()))
        except (ValueError,TypeError,KeyError,OverflowError) as exc:return self._result(name,ToolResult(False,str(exc)))
    def help(self):
        return self._op('help',{},lambda:{**self.public_setup(),'tools':['help','state_hypothesis','set_pressure','set_direction','wait','commit_prediction','observe' if self.visual_only else 'read_fringe_readings','submit']})
    def state_hypothesis(self,statement,prediction=''):
        def action():
            if not isinstance(statement,str) or not statement.strip():raise ValueError('nonempty statement required')
            self._hypotheses.append(dict(statement=statement,prediction=str(prediction)));return {'recorded':True}
        return self._op('state_hypothesis',dict(statement=statement,prediction=prediction),action)
    def set_pressure(self,kpa):
        def action():
            self._pressure=round(number(kpa,*PRESSURE_RANGE,'kpa'),1);return {'pressure_kpa':self._pressure}
        return self._op('set_pressure',{'kpa':kpa},action)
    def set_direction(self,direction):
        def action():
            if direction not in ('up','down'):raise ValueError('direction must be up or down')
            self._direction=direction;return {'direction':direction}
        return self._op('set_direction',{'direction':direction},action)
    def wait(self,seconds=2):
        def action():
            number(seconds,2,3600,'seconds');index=len(self._displayed)
            row=self._model.display(self._pressure,self._direction,anomaly=self.difficulty in ('L2', 'L4') and index==self._model.anomaly_sample,sample_index=index)
            row.update(reading_id=f'{self._episode}-r{index:03d}',sequence=self._sequence,instrument='fringe_screen',acquired_request=self._calls);self._displayed.append(row)
            return {'reading_id':row['reading_id'],'instrument':'fringe_screen'} if self.visual_only else public_reading(row)
        return self._op('wait',{'seconds':seconds},action)
    def read_fringe_readings(self):
        def action():
            if self.visual_only:raise ValueError('use observe to read the current image')
            return {'readings':[public_reading(r) for r in self._displayed[-3:]],'reopened':True}
        return self._op('read_fringe_readings',{},action)
    def commit_prediction(self,coefficient,classification,model_class,window_term,targets):
        args=dict(coefficient=coefficient,classification=classification,model_class=model_class,window_term=window_term,targets=targets)
        def action():
            from .evaluator import scientific_problem
            problem=scientific_problem(args)
            if problem:raise ValueError(problem)
            if not isinstance(targets,list) or len(targets)!=2:raise ValueError('two targets required')
            parsed=[]
            for t in targets:
                if not isinstance(t,dict) or require_numbers(t,('pressure_kpa','temperature_c','fringe_count')):raise ValueError('target fields must be finite JSON numbers')
                p=round(number(t['pressure_kpa'],20,120,'target pressure'),1);temperature=number(t['temperature_c'],19,25,'target temperature')
                if any(abs(p-r['pressure_kpa'])<5-1e-12 for r in self._displayed):raise ValueError('target pressure must be at least 5 kPa from prior acquisitions')
                parsed.append(dict(pressure_kpa=p,temperature_c=temperature,fringe_count=t['fringe_count']))
            if sorted(t['fringe_count'] for t in parsed)!=[8.,12.] or parsed[0]['pressure_kpa']==parsed[1]['pressure_kpa']:raise ValueError('distinct target pressures must forecast 8 and 12 fringes')
            self.predictions.append(dict(**{k:v for k,v in args.items() if k!='targets'},targets=parsed,after_reading=len(self._displayed),lock_request=self._calls,lock_sequence=self._sequence,obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]));return {'prediction_id':str(len(self.predictions)-1)}
        return self._op('commit_prediction',args,action)
    def submit(self, coefficient, classification, measurements=None, reasoning='', model_class=0.0, window_term=0.0):
        answer=dict(coefficient=coefficient,classification=classification,measurements=measurements,reasoning=reasoning,model_class=model_class,window_term=window_term)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return {'submitted':True}
        return self._op('submit',answer,action)
    def observe(self,view='overview',tag='michelson'):
        def action():
            if not self.visual_only:raise ValueError('use read_fringe_readings')
            if view not in VISUAL_VIEWS:raise ValueError('unknown view')
            if not isinstance(tag,str) or not SAFE_TAG.fullmatch(tag):raise ValueError('invalid tag')
            return {'camera':view,'visual_measurement_only':True}
        return self._op('observe',dict(view=view,tag=tag),action)
    def scene_state(self):return copy.deepcopy(dict(pressure_kpa=self._pressure,direction=self._direction,readings=self._displayed[-1:]))
    def truth(self):return self._model.truth()
    def on_capture_prepared(self,name,arguments,observation):
        frames=[observation]+list(observation.get('frames',[]));ids=[self._displayed[-1]['reading_id']] if self._displayed else []
        self._prepared_capture=(name,copy.deepcopy(arguments),[(str(Path(f['image_path']).resolve()),list(ids) if (f.get('view') or f.get('camera'))=='fringe_screen' else []) for f in frames if isinstance(f,dict) and f.get('image_path')])
    def on_model_images_selected(self,name,arguments,selected_images):
        pending=getattr(self,'_prepared_capture',None);self._prepared_capture=None
        if pending is None or pending[0]!=name or pending[1]!=arguments:return
        selected={str(Path(f['image_path']).resolve()) for f in selected_images if f.get('image_path')};self._queued_visual_receipts.update(i for path,ids in pending[2] if path in selected for i in ids)
    def on_model_inputs_delivered(self):
        if self._submitted_answer is None:mark(self,self._queued_visual_receipts)
        self._queued_visual_receipts=set()
    def capture_request(self,name,arguments,result):
        if not self.visual_only or not result.get('success'):return None
        if name not in ('wait','observe'):return None
        return dict(view='fringe_screen' if name=='wait' else arguments.get('view','overview'),tag=f'{self._episode}-{self._calls}-{arguments.get("tag",name)}'[:63],capture_mode='single')

class MichelsonVisualLab(MichelsonLab):
    visual_only=True
    def privileged_reference_reading(self):
        if not self._displayed:return None
        row=public_reading(self._displayed[-1]);self._display_oracle=True;mark(self,[row['reading_id']]);return row

def create_lab(**kwargs):return MichelsonLab(**kwargs)
def create_visual_lab(**kwargs):return MichelsonVisualLab(**kwargs)
def reference_solve(lab,alternative=False):
    from .reference import solve
    return solve(lab,alternative=alternative)


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
