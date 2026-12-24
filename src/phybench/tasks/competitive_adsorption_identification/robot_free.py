"""Continuous cartridge history and immutable, actually obtained display events."""
from phybench.core.sparse_observation import sparse_fault
import copy
import math
import secrets
import numpy as np
from phybench.robot_free.calculator import CalculationTools
from phybench.robot_free.user_arithmetic import UserArithmetic
from phybench.robot_free.measured_lab import MeasuredLab,number
from phybench.robot_free.evidence_receipts import delivered_views,mark,received
from phybench.core.prospective import ProspectiveLab
from phybench.core.outcomes import OutcomeLabMixin
from .calculation import candidate_response,valid_parameters,valid_condition
from .model import Model,advance
from .contract import SETUP,HOLDOUT
from .evaluator import evaluate_episode
VISUAL_VIEWS=('overview','breakthrough','effluent_a','effluent_b','column')

class ExperimentLab(UserArithmetic,OutcomeLabMixin,ProspectiveLab,CalculationTools,MeasuredLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    accepts_equivalent_observation_ids = True
    review_observation_fields = {
        "reading_id": ("reading_id",), "event": ("event",), "event_id": ("event",),
    }
    difficulties = ("L1", "L2", "L3", "L4")
    candidate_response=staticmethod(candidate_response)
    task_id='competitive_adsorption_identification';views=VISUAL_VIEWS
    instrument_views=('effluent_a','effluent_b')
    operations=('calculate','calculate_candidates','replace_cartridge','set_feed','set_flow','acquire','calculate_response','commit_prediction')
    measurement_units={'effluent_a':'mmol/L','effluent_b':'mmol/L'}
    measurement_views={k:k for k in measurement_units}
    def __init__(self,**kw):
        super().__init__(**kw);self._model=Model(self.seed,self.difficulty)
        self._episode=secrets.token_hex(6);self._evidence_receipts=set()
        self.state=np.zeros((3,3,2));self.feed_a=.6;self.feed_b=0.;self.flow=.04
        self.cartridge=0;self.elapsed=0.;self.events=[];self.lock=None;self.commitments=[]
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self, {"tools":["help","state_hypothesis",*getattr(self,"operations",()),"observe" if self.visual_only else "read_instruments","submit"]})
    def _record(self,*args,**kw):
        row=super()._record(*args,**kw)
        row['reading_id']=f'{self._episode}:{len(self._displayed)-1:03d}'
        return row
    def on_capture_succeeded(self,name,arguments,observation):
        views=delivered_views(observation)
        if self.events:
            current=set(self.events[-1]['ids'])
            mark(self,[r['reading_id'] for r in self._displayed if r['reading_id'] in current and r['instrument'] in views])
    def reference_readings(self):
        """Privileged CPU display oracle; never evidence of RTX or pixel recognition."""
        rows=super().reference_readings();mark(self,[r['reading_id'] for r in rows]);return rows
    def obtained_ids(self):return {r['reading_id'] for r in self._displayed if received(self,r['reading_id'])}
    def replace_cartridge(self):
        def action():
            if self.cartridge>=12:raise ValueError('cartridge inventory exhausted')
            self.cartridge+=1;self.state=np.zeros((3,3,2));self.elapsed=0.
            return dict(cartridge=self.cartridge)
        return self._operation('replace_cartridge',{},action)
    def set_feed(self,feed_a,feed_b):
        def action():
            a=number(feed_a,0,1.2,'feed_a');b=number(feed_b,0,1.2,'feed_b');self.feed_a,self.feed_b=a,b
        return self._operation('set_feed',dict(feed_a=feed_a,feed_b=feed_b),action)
    def set_flow(self,flow):
        def action():self.flow=number(flow,.02,.08,'flow')
        return self._operation('set_flow',dict(flow=flow),action)
    def acquire(self,duration):
        def action():
            if not self.cartridge:raise ValueError('install a cartridge before acquisition')
            if len(self.events)>=18:raise ValueError('acquisition allowance exhausted')
            c=valid_condition(self.feed_a,self.feed_b,self.flow,duration)
            t,values,state=advance(self._model.parameters,self.state,**c)
            eid=len(self.events);ids=[];shown=np.round(values,3)
            if self.difficulty in ('L2', 'L4') and sparse_fault(self.seed, self.task_id, eid):shown[2,0]+=.08
            for j,time in enumerate(t):
                for col,inst in enumerate(self.measurement_units):
                    ids.append(self._record(inst,round(float(shown[j,col]),3),'mmol/L',event=eid,
                        time_min=round(float(time+self.elapsed),6),point=j)['reading_id'])
            self.events.append(dict(index=eid,condition=c,cartridge=self.cartridge,start_time=self.elapsed,ids=ids))
            self.state=state;self.elapsed+=c['duration']
            return dict(event=eid,cartridge=self.cartridge)
        return self._operation('acquire',dict(duration=duration),action)
    def calculate_response(self,parameters,history):
        return self._operation('calculate_response',dict(parameters=parameters,history=history),
            lambda:candidate_response(parameters=parameters,history=history))
    def commit_prediction(self,mechanism,parameters,predictions,validation_condition=None):
        def action():
            if mechanism not in ('single_domain','dual_domain'):raise ValueError('invalid mechanism')
            p=valid_parameters(parameters)
            if mechanism=='single_domain' and p[4:]!=[0.,0.]:raise ValueError('single domain requires both slow parameters zero')
            if mechanism=='dual_domain' and min(p[4:])<=0:raise ValueError('dual domain requires positive slow fraction and rate')
            if (not isinstance(predictions,list) or len(predictions)!=4 or
                    any(type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=2 for v in predictions)):
                raise ValueError('four finite numeric endpoint concentrations between 0 and 2 required')
            c=copy.deepcopy(HOLDOUT) if validation_condition is None else valid_condition(**validation_condition)
            if min(c['feed_a'],c['feed_b'])<=0:raise ValueError('validation must contain both species')
            if any(max(abs(e['condition']['feed_a']-c['feed_a'])/.05,
                    abs(e['condition']['feed_b']-c['feed_b'])/.05,
                    abs(e['condition']['flow']-c['flow'])/.005)<1-1e-9 for e in self.events):
                raise ValueError('use a new target separated by at least 0.05 mmol/L in one feed or 0.005 L/min in flow from every previous acquisition')
            basis=self.obtained_ids()
            complete=[e for e in self.events if set(e['ids'])<=basis]
            if len({e['cartridge'] for e in complete})<2:
                raise ValueError('obtain two complete independent-cartridge events before commitment')
            lock=dict(mechanism=mechanism,parameters=p,predictions=list(predictions),event_count=len(self.events),
                cartridge=self.cartridge,basis_ids=sorted(basis),condition=c)
            self.commitments.append(lock);self.lock=lock
            return dict(commitment_id=len(self.commitments)-1,validation_condition=c)
        return self._operation('commit_prediction',dict(mechanism=mechanism,parameters=parameters,predictions=predictions,
            validation_condition=validation_condition),action)
    def submit(self, measurements=None, reasoning="", *, mechanism=None, parameters=None):
        answer = dict(measurements=measurements, reasoning=reasoning, mechanism=mechanism, parameters=parameters)
        def action():
            from .evaluator import submission_problem
            for key in ('mechanism', 'parameters'):
                if answer[key] is None and self.lock is not None:
                    answer[key] = copy.deepcopy(self.lock.get(key))
            problem = submission_problem(self, answer)
            if problem: raise ValueError(problem)
            self._submitted_answer = copy.deepcopy(answer)
            return {"submitted": True}
        return self._operation("submit", answer, action)
    def truth(self):return self._model.truth()
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,cartridge=self.cartridge,
        feed_a=self.feed_a,feed_b=self.feed_b,flow=self.flow,elapsed=self.elapsed))

class VisualLab(ExperimentLab):visual_only=True
def create_lab(**kw):return ExperimentLab(**kw)
def create_visual_lab(**kw):return VisualLab(**kw)
def reference_solve(lab, *, alternative=False):
    from .reference import solve
    return solve(lab, alternative=alternative)
DEMO_SHOTS={'acquire':('breakthrough','effluent_a','effluent_b'),'replace_cartridge':('column',)}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
