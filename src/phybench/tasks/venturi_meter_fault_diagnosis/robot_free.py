"""Independent pressure acquisitions and single technician interventions."""
from phybench.robot_free.obtained_readings import ObtainedLab
import copy
from .contract import INSTRUMENT_HELP, SCIENTIFIC_PROMPT, SUBMIT_CONTRACT
from phybench.robot_free.measured_lab import MeasuredLab, number
from .model import VenturiModel,FAULTS
from .constants import REPLACEMENT_TAU_S

VISUAL_VIEWS = ('overview','instruments','working_gauge','reference_gauge','collection_cylinder','timer','valve')


class VenturiMeterFaultDiagnosisLab(ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id = 'venturi_meter_fault_diagnosis'
    difficulties=('L1','L2','L3','L4')
    views = VISUAL_VIEWS
    instrument_views = ('working_gauge','reference_gauge','collection_cylinder')
    operations = ('set_flow','wait','acquire','collect','record_diagnosis','zero_meter','replace_line','lock_repair')
    measurement_units = {'working_pa':'Pa','reference_pa':'Pa','volume_ml':'mL','collection_s':'s','elapsed_s':'s'}
    measurement_views = {'working_pa':'working_gauge','reference_pa':'reference_gauge','volume_ml':'collection_cylinder','collection_s':'timer','elapsed_s':'working_gauge'}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model = VenturiModel(self.seed,self.difficulty)
        self._config=copy.deepcopy(self._model.config)
        self.elapsed = 0.
        self.records = []
        self.collections = []
        self.repairs = []
        self.diagnosis = None
        self.locked = False
        self.anomaly_id = None
        self.step_time = 0.
        self.step_id = 0
        self.step_from = 0.
        self.source_settled = True

    def public_setup(self):
        return {'instruments':INSTRUMENT_HELP,'goal':SCIENTIFIC_PROMPT,'submission':SUBMIT_CONTRACT,
                'flow_range_l_min':[0,2],'maximum_tool_requests':200,
                'resolutions':{'working_pa':1,'reference_pa':1,'volume_ml':1,'collection_s':.1,'elapsed_s':.1}}

    def set_flow(self, l_min):
        def action():
            value = number(l_min,0,2,'l_min')
            self.step_from = self._model.flow
            self.source_settled = self.elapsed-self.step_time>=60 or (self.elapsed==0 and self._model.flow==0)
            self.step_id += 1
            self._model.flow = value
            self.step_time = self.elapsed
        return self._operation('set_flow',dict(l_min=l_min),action)

    def wait(self, seconds):
        def action():
            dt = number(seconds,0,120,'seconds')
            if abs(dt*10-round(dt*10))>1e-7:
                raise ValueError('seconds must be a multiple of 0.1')
            self._model.advance(dt)
            self.elapsed += dt
        return self._operation('wait',dict(seconds=seconds),action)

    def acquire(self):
        def action():
            first = len(self._displayed)
            value = self._model.display_working(len(self.records))
            reference = self._model.display(self._model.pressure())
            row = self._record('working_pa',value,'Pa')
            if self.anomaly_id == 'pending':
                self.anomaly_id = row['reading_id']
            self._record('reference_pa',reference,'Pa')
            self._record('elapsed_s',round(self.elapsed,1),'s')
            self.records.append(dict(ids=[r['reading_id'] for r in self._displayed[first:]],flow=self._model.flow,time=self.elapsed,
                step_id=self.step_id,step_from=self.step_from,source_settled=self.source_settled,
                since_step=self.elapsed-self.step_time,working=value,reference=reference,locked=self.locked,sequence=self._sequence))
        return self._operation('acquire',{},action)

    def collect(self, seconds):
        def action():
            dt = number(seconds,10,60,'seconds')
            if abs(dt*10-round(dt*10))>1e-7:
                raise ValueError('seconds must be a multiple of 0.1')
            if self._model.flow<=0:
                raise ValueError('positive flow is required for collection')
            collection_started = self.elapsed
            self._model.advance(dt)
            self.elapsed += dt
            first = len(self._displayed)
            self._record('volume_ml',self._model.display(self._model.flow*1000*dt/60),'mL')
            self._record('collection_s',round(dt,1),'s')
            self._record('reference_pa',self._model.display(self._model.pressure()),'Pa')
            self.collections.append(dict(ids=[r['reading_id'] for r in self._displayed[first:]],flow=self._model.flow,reference=self._latest['reference_pa']['value'],locked=self.locked,sequence=self._sequence,
                since_step_at_start=collection_started-self.step_time))
        return self._operation('collect',dict(seconds=seconds),action)

    def record_diagnosis(self,fault,evidence_reading_ids=None):
        def action():
            if fault not in (*FAULTS,'other'):raise ValueError('unknown fault classification')
            self.diagnosis=dict(fault=fault,ids=copy.deepcopy(evidence_reading_ids),sequence=self._sequence)
        return self._operation('record_diagnosis',dict(fault=fault,evidence_reading_ids=evidence_reading_ids),action)

    def zero_meter(self, correction_pa):
        def action():
            correction = number(correction_pa,-400,400,'correction_pa')
            if self.locked or len(self.repairs)>=2:
                raise ValueError('at most two interventions before optional repair lock')
            if self._model.flow!=0:
                raise ValueError('close flow before zero correction')
            self._model.offset -= correction
            self.repairs.append('zero_offset')
        return self._operation('zero_meter',dict(correction_pa=correction_pa),action)

    def replace_line(self):
        def action():
            if self.locked or len(self.repairs)>=2:
                raise ValueError('at most two interventions before optional repair lock')
            if self._model.flow!=0:
                raise ValueError('close flow before replacing the line')
            self._model.tau = REPLACEMENT_TAU_S
            self._model.curvature=0.
            self.repairs.append('slow_line')
        return self._operation('replace_line',{},action)

    def lock_repair(self):
        def action():
            if self.locked:
                raise ValueError('repair lock already set')
            self.locked = True
        return self._operation('lock_repair',{},action)

    def submit(self,fault,a_pa_per_l_min,b_pa_per_l_min_squared,initial_tau_s,channel_coefficients,
               measurements=None,reasoning=None):
        answer=dict(fault=fault,a_pa_per_l_min=a_pa_per_l_min,b_pa_per_l_min_squared=b_pa_per_l_min_squared,
                    initial_tau_s=initial_tau_s,channel_coefficients=channel_coefficients,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return dict(fault=self._model.fault,a=self._model.a,b=self._model.b,initial_offset=self._model.initial_offset,
            initial_tau=self._model.initial_tau,channel_coefficients=self._model.coefficients(True),final_offset=self._model.offset,final_tau=self._model.tau,anomaly_id=self.anomaly_id)

    def scene_state(self):
        return dict(instrument_records=copy.deepcopy(list(self._latest.values())),flow_l_min=self._model.flow,locked=self.locked)


class VenturiMeterFaultDiagnosisVisualLab(VenturiMeterFaultDiagnosisLab):
    visual_only = True


def create_lab(*,seed,output_dir,difficulty=None):
    return VenturiMeterFaultDiagnosisLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def create_visual_lab(*,seed,output_dir,difficulty=None):
    return VenturiMeterFaultDiagnosisVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)


from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
