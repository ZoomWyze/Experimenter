"""Steady harmonic acquisition with calibrated drive and two complex probes."""
from phybench.core.sparse_observation import sparse_fault
import copy
import secrets
from phybench.core.outcomes import OutcomeLabMixin
from phybench.robot_free.evidence_receipts import MeasuredEvidenceReceipts,received
from phybench.robot_free.user_arithmetic import UserArithmetic
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import CoupledModel
from .contract import SETUP
VISUAL_VIEWS=('overview','coupled_carts','dual_displacement','response_plot','instruments')
class CoupledLab(UserArithmetic,OutcomeLabMixin,MeasuredEvidenceReceipts,MeasuredLab):
    def private_measurement_targets(self):
        from phybench.core.observation_targets import event_channel_targets
        return event_channel_targets(self, ('x2_in_phase',))

    difficulties = ("L1", "L2", "L3", "L4")
    task_id='coupled_mode_identification';views=VISUAL_VIEWS;instrument_views=('dual_displacement','response_plot')
    operations=('set_frequency','set_drive','set_force','set_added_mass','acquire','commit_prediction')
    measurement_units={k:'mm' for k in ('x1_in_phase','x1_quadrature','x2_in_phase','x2_quadrature')}
    measurement_views={k:'dual_displacement' for k in measurement_units}
    def __init__(self,**kwargs):
        super().__init__(**kwargs);self._model=CoupledModel(self.seed,self.difficulty);self.frequency=.5;self.drive=0;self.force=.001;self.added_mass=0.;self.events=[];self.predictions=[];self._episode=secrets.token_hex(6);self._evidence_receipts=set()
    def public_setup(self):
        from phybench.core.discovery_contract import help_observation
        return help_observation(self, {"tools":["help","state_hypothesis",*getattr(self,"operations",()),"observe" if self.visual_only else "read_instruments","submit"]})
    def _record(self,*args,**kwargs):
        row=super()._record(*args,**kwargs);row['reading_id']=f'{self._episode}:{len(self._displayed)-1:03d}';return row
    def reference_readings(self):
        self._display_oracle=True
        return super().reference_readings()
    def set_frequency(self,frequency_hz):
        def action():self.frequency=number(frequency_hz,.3,3,'frequency_hz');return dict(frequency_setting_hz=self.frequency)
        return self._operation('set_frequency',dict(frequency_hz=frequency_hz),action)
    def set_drive(self,drive):
        def action():
            v=number(drive,0,1,'drive')
            if v!=int(v):raise ValueError('drive must be 0 or 1')
            self.drive=int(v);return dict(drive=self.drive)
        return self._operation('set_drive',dict(drive=drive),action)
    def set_force(self,force_n):
        def action():self.force=number(force_n,.0005,.002,'force_n');return dict(force_setting_n=self.force)
        return self._operation('set_force',dict(force_n=force_n),action)
    def set_added_mass(self,mass_kg):
        def action():self.added_mass=number(mass_kg,0,.15,'mass_kg');return dict(added_mass_kg=self.added_mass)
        return self._operation('set_added_mass',dict(mass_kg=mass_kg),action)
    def settings(self):return dict(frequency=self.frequency,drive=self.drive,force=self.force,added_mass=self.added_mass)
    def acquire(self):
        def action():
            eid='event-'+str(len(self.events));start=len(self._displayed);z=self._model.measure(self.frequency,self.drive,self.force,self.added_mass);anomaly=sparse_fault(self.seed, self.task_id, len(self.events)) and self.difficulty in ('L2', 'L4')
            values=[z[0].real,z[0].imag,z[1].real,z[1].imag]
            if anomaly:values[2]+=.12
            for k,v in zip(self.measurement_units,values):self._record(k,round(float(v),3),'mm',event_id=eid)
            self.events.append(dict(event_id=eid,settings=self.settings(),anomaly=anomaly,reading_ids=[r['reading_id'] for r in self._displayed[start:]]))
            return dict(event_id=eid,settings=self.settings())
        return self._operation('acquire',{},action)
    def commit_prediction(self,x1_in_phase,x1_quadrature,x2_in_phase,x2_quadrature):
        values=dict(x1_in_phase=x1_in_phase,x1_quadrature=x1_quadrature,x2_in_phase=x2_in_phase,x2_quadrature=x2_quadrature)
        def action():
            from phybench.core.outcomes import require_numbers
            problem=require_numbers(values,values)
            if problem:raise ValueError(problem)
            parsed=[number(v,-100,100,k) for k,v in values.items()]
            if self.predictions and self.predictions[-1]['after_event']==len(self.events):
                raise ValueError('acquire the pending prediction target before revising')
            self.predictions.append(dict(settings=self.settings(),values=parsed,after_event=len(self.events),
                obtained_ids=[r['reading_id'] for r in self._displayed if received(self,r['reading_id'])]))
            return dict(prediction_locked=True,attempt=len(self.predictions))
        return self._operation('commit_prediction',values,action)
    def submit(self, response_family, k1_n_m, k2_n_m, k12_n_m, k23_n_m, k3_n_m, measurements=None, reasoning='', measurement_assessment=None):
        answer=dict(response_family=response_family,k1_n_m=k1_n_m,k2_n_m=k2_n_m,k12_n_m=k12_n_m,k23_n_m=k23_n_m,k3_n_m=k3_n_m,measurements=measurements,reasoning=reasoning,measurement_assessment=measurement_assessment)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer);return {'submitted':True}
        return self._operation('submit',answer,action)
    def scene_state(self):return copy.deepcopy(dict(displayed=self._displayed,events=self.events,settings=self.settings()))
    def truth(self):return self._model.truth()
class CoupledVisualLab(CoupledLab):visual_only=True
def create_lab(**kwargs):return CoupledLab(**kwargs)
def create_visual_lab(**kwargs):return CoupledVisualLab(**kwargs)
from .evaluator import evaluate_episode
from .reference_agent import reference_solve


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
