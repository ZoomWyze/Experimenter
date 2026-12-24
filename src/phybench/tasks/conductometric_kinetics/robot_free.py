"""Single-action timed conductivity acquisitions shared by both tracks."""
from phybench.core.sparse_observation import sparse_fault
import copy
import secrets
from phybench.robot_free.measured_lab import MeasuredLab, number
from phybench.robot_free.evidence_receipts import MeasuredEvidenceReceipts
from phybench.core.outcomes import OutcomeLabMixin
from phybench.core.prospective import ProspectiveLab
from .model import ConductometricKineticsModel

VISUAL_VIEWS = ('overview','instruments','conductivity_meter','thermometer','dispenser')


class ConductometricKineticsLab(OutcomeLabMixin,MeasuredEvidenceReceipts,ProspectiveLab,MeasuredLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    difficulties = ("L1", "L2", "L3", "L4")
    task_id = 'conductometric_kinetics'
    views = VISUAL_VIEWS
    instrument_views = ('conductivity_meter','thermometer')
    operations = ('measure_standard','prepare','wait')
    measurement_units = {'conductivity':'mS/cm','temperature':'degC','time':'s'}
    measurement_views = {'conductivity':'conductivity_meter','temperature':'thermometer','time':'conductivity_meter'}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model = ConductometricKineticsModel(seed=self.seed,difficulty=self.difficulty)
        self.records, self.standards = [], []
        self.run, self.elapsed, self.mixture = 0, 0., None
        self._episode = secrets.token_hex(6)
        self._evidence_receipts = set()

    def _record(self,*args,**kwargs):
        row=super()._record(*args,**kwargs)
        row['reading_id']=f'{self._episode}:{len(self._displayed)-1:03d}'
        return row

    def reference_readings(self):
        """Privileged CPU display oracle; not a real image-reading receipt."""
        self._display_oracle=True
        return super().reference_readings()

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})

    def measure_standard(self, certified_ms_cm):
        def action():
            certified = number(certified_ms_cm,1.41,1.41,'certified_ms_cm')
            value = certified + self._model.hidden['conductivity_offset']
            suspect = self._model.standard_display_offset != 0 and sparse_fault(self.seed, self.task_id, len(self.standards))
            if suspect:
                value += self._model.standard_display_offset
            self._latest.clear()
            row = self._record('conductivity',round(value,2),'mS/cm',sample_id='standard-'+str(len(self.standards)))
            self.standards.append(dict(id=row['reading_id'],value=row['value']))
            if suspect:
                if self._model.anomaly_id is None:
                    self._model.anomaly_id = row['reading_id']
                self._model.anomaly_ids.add(row['reading_id'])
        return self._operation('measure_standard',{'certified_ms_cm':certified_ms_cm},action)

    def prepare(self, ester_ml, base_ml, temperature_c):
        def action():
            ester = number(ester_ml,10,40,'ester_ml')
            base = number(base_ml,10,40,'base_ml')
            temperature = number(temperature_c,20,40,'temperature_c')
            self.mixture = (ester,base,temperature)
            self.run += 1
            self.elapsed = 0.
            self._acquire()
        return self._operation('prepare',dict(ester_ml=ester_ml,base_ml=base_ml,temperature_c=temperature_c),action)

    def _acquire(self):
        first = len(self._displayed)
        ester,base,temp = self.mixture
        self._record('conductivity',round(self._model.value(self.elapsed,ester,base,temp),2),'mS/cm',sample_id=self.run)
        self._record('temperature',round(temp,1),'degC',sample_id=self.run)
        self._record('time',round(self.elapsed),'s',sample_id=self.run)
        self.records.append(dict(run=self.run,t=self.elapsed,ester=ester,base=base,temp=temp,
            value=self._displayed[first]['value'],ids=[r['reading_id'] for r in self._displayed[first:]]))

    def wait(self, seconds):
        def action():
            dt = number(seconds,1,3600,'seconds')
            if self.mixture is None:
                raise ValueError('prepare a mixture first')
            if self.elapsed + dt > 7200:
                raise ValueError('maximum reaction time is 7200 s')
            self.elapsed += dt
            self._acquire()
        return self._operation('wait',{'seconds':seconds},action)

    def submit(self, k_ref, activation_energy_kj_mol, effective_ester_fraction, measurements=None, reasoning=''):
        answer=dict(k_ref=k_ref,activation_energy_kj_mol=activation_energy_kj_mol,
            effective_ester_fraction=effective_ester_fraction,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import submission_problem
            problem=submission_problem(self,answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return self._model.truth()

    def scene_state(self):
        return dict(instrument_records=copy.deepcopy(list(self._latest.values())),mixture=self.mixture,elapsed_s=self.elapsed)


class ConductometricKineticsVisualLab(ConductometricKineticsLab):
    visual_only = True


def create_lab(**kwargs):
    return ConductometricKineticsLab(**kwargs)


def create_visual_lab(**kwargs):
    return ConductometricKineticsVisualLab(**kwargs)


def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)


from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
