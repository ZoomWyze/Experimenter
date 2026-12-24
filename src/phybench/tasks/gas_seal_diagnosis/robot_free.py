"""Single-action gas tools, persistent mass history and independent validation."""
from __future__ import annotations
from phybench.robot_free.obtained_readings import ObtainedLab
import copy
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import GasModel,R,TEMPERATURE_K,AMBIENT_PA,DEAD_VOLUME_ML
from .contract import INSTRUMENT_HELP, SCIENTIFIC_PROMPT, SUBMIT_CONTRACT

VISUAL_VIEWS = ('overview','instruments','pressure_gauge','volume_scale','gas_thermometer','timer')


class GasLab(ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id = 'gas_seal_diagnosis'
    difficulties=('L1','L2','L3','L4')
    views = VISUAL_VIEWS
    instrument_views = ('pressure_gauge','volume_scale')
    operations = ('set_volume','set_isolation_valve','wait','replace_seal','set_seal_compression','start_validation')
    measurement_units = {'pressure_kpa':'kPa','volume_ml':'mL','temperature_c':'degC','elapsed_s':'s'}
    measurement_views = {k:('volume_scale' if k=='volume_ml' else 'pressure_gauge') for k in measurement_units}

    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self._model = GasModel(self.seed,self.difficulty)
        self._config = self._model.config
        self.volume,self.elapsed,self.hold = 160.,0.,0
        self.valve = 'closed'
        self.phase = 'diagnosis'
        self.repairs,self.vents,self.records = [],[],[]
        self.anomaly_id = None
        self.compression = None
        self.adjustments = []

    def public_setup(self):
        return {'goal':SCIENTIFIC_PROMPT,'instrument_manual':INSTRUMENT_HELP,'submission_contract':SUBMIT_CONTRACT,'scale_range_ml':[110.,190.],'dead_volume_ml':DEAD_VOLUME_ML,
                'pressure_range_kpa':[80.,250.],'ambient_pressure_kpa':AMBIENT_PA/1000,
                'bath_temperature_k':TEMPERATURE_K,'initial_scale_ml':150.,'initial_valve':'closed',
                'resolutions':{'pressure_kpa':self._config['noise']['pressure_resolution_kpa'],'volume_ml':1.,'temperature_c':.2,'elapsed_s':1.},
                'seal_compression_range':[0.,1.],'seal_compression_step':.01,'maximum_tool_requests':200}

    def set_volume(self,ml):
        def action():
            scale = number(ml,110.,190.,'ml')
            total = scale+DEAD_VOLUME_ML
            p = self._model.pressure(total)/1000 if self.valve=='closed' else AMBIENT_PA/1000
            if not 80.<=p<=250.:
                raise ValueError('requested volume would exceed the pressure range')
            self.volume = total
            if self.valve=='open':
                self._model.advance(total,0.,True)
            self.hold += 1
        return self._operation('set_volume',{'ml':ml},action)

    def set_isolation_valve(self,position):
        def action():
            if position not in ('open','closed'):
                raise ValueError('position must be open or closed')
            self.valve = position
            self.hold += 1
            if position=='open':
                self._model.advance(self.volume,0.,True)
                self.vents.append(self._sequence)
        return self._operation('set_isolation_valve',{'position':position},action)

    def wait(self,seconds):
        def action():
            dt = number(seconds,0.,300.,'seconds')
            if dt!=round(dt):
                raise ValueError('seconds must be an integer number of seconds')
            self._model.advance(self.volume,dt,self.valve=='open')
            self.elapsed += dt
            first = len(self._displayed)
            pressure = self._model.display_pressure(self.volume,len(self.records))
            for name,value,unit in [('pressure_kpa',pressure,'kPa'),
                    ('volume_ml',round(self.volume-DEAD_VOLUME_ML),'mL'),
                    ('temperature_c',30.,'degC'),('elapsed_s',self.elapsed,'s')]:
                self._record(name,value,unit,hold_id=self.hold,sample_id=len(self.records),phase=self.phase)
            if self.anomaly_id == 'pending':
                self.anomaly_id = self._displayed[first]['reading_id']
            self.records.append(dict(hold_id=self.hold,time=self.elapsed,total_volume=self.volume,
                pressure=pressure,phase=self.phase,valve=self.valve,before_repair=not self.repairs,compression=self.compression,
                ids=[r['reading_id'] for r in self._displayed[first:]],sequence=self._sequence))
        return self._operation('wait',{'seconds':seconds},action)

    def replace_seal(self):
        def action():
            if self.phase!='diagnosis' or self.repairs:
                raise ValueError('only one seal replacement before validation is allowed')
            if self.valve!='closed':
                raise ValueError('close the isolation valve before replacing the external seal cartridge')
            self.compression = 0.
            self._model.beta = 0.
            self._model.k = self._model.assembled_conductance(self.compression)
            self.repairs.append(self._sequence)
            self.hold += 1
        return self._operation('replace_seal',{},action)

    def set_seal_compression(self,fraction):
        def action():
            value = number(fraction,0.,1.,'fraction')
            if abs(value*100-round(value*100))>1e-8:
                raise ValueError('fraction must be a multiple of 0.01')
            if self.phase!='diagnosis' or not self.repairs or self.valve!='closed':
                raise ValueError('adjust the replacement cartridge only before validation with the valve closed')
            self.compression = value
            self._model.k = self._model.assembled_conductance(value)
            self.adjustments.append(self._sequence)
            self.hold += 1
        return self._operation('set_seal_compression',{'fraction':fraction},action)

    def start_validation(self):
        def action():
            if self.phase!='diagnosis':
                raise ValueError('validation already started')
            self.phase = 'validation'
            self.hold += 1
        return self._operation('start_validation',{},action)

    def submit(self,initial_gas_amount_mol,initial_seal_status,leak_conductance_coefficients,
               final_seal_status,measurements=None,reasoning=None):
        answer=dict(initial_gas_amount_mol=initial_gas_amount_mol,initial_seal_status=initial_seal_status,
                    leak_conductance_coefficients=leak_conductance_coefficients,final_seal_status=final_seal_status,
                    measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return {'initial_gas_amount_mol':self._model.initial_n,'leak_coefficient_mol_s_pa':self._model.initial_k,
                'pressure_dependence':self._model.initial_beta,
                'initial_seal_status':'leaking' if self._model.initial_k else 'sealed',
                'leak_conductance_coefficients':[self._model.initial_k,self._model.initial_k*self._model.initial_beta],
                'final_k':self._model.k,'final_gas_amount_mol':self._model.n,'anomaly_id':self.anomaly_id}

    def scene_state(self):
        return {'instrument_records':copy.deepcopy(list(self._latest.values())),
                'scale_setting_ml':self.volume-DEAD_VOLUME_ML,'valve':self.valve,
                'seal_replaced':bool(self.repairs),'seal_compression':self.compression,'phase':self.phase}


class GasVisualLab(GasLab):
    visual_only = True


def create_lab(*,seed,output_dir,difficulty=None):
    return GasLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def create_visual_lab(*,seed,output_dir,difficulty=None):
    return GasVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)


from .evaluator import evaluate_episode  # noqa: E402


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
