import copy
"""Public operations and image-only variant; shared scientific result contract."""
from phybench.robot_free.obtained_readings import ObtainedLab
from phybench.robot_free.measured_lab import MeasuredLab,number
from .model import OpampDistortionDiagnosisModel as Model,FAULTS,SCOPE_FIELDS
from .evaluator import evaluate_episode
from .contract import SCIENTIFIC_PROMPT,INSTRUMENT_HELP,SUBMIT_CONTRACT
VISUAL_VIEWS=('overview','scope','generator','power_meter','circuit_board')
SCOPE=SCOPE_FIELDS

class OpampLab(ObtainedLab):
    task_id='opamp_distortion_diagnosis'
    difficulties=('L1','L2','L3','L4')
    views=VISUAL_VIEWS
    instrument_views=VISUAL_VIEWS[1:]
    operations=('set_frequency','set_amplitude','acquire_scope','acquire_step','measure_rails',
                'power_off','replace_module','power_on','start_validation')
    measurement_units={**{k:'V' for k in SCOPE},'slope_v_per_us':'V/us','phase_deg':'deg','step_slew_v_per_us':'V/us','positive_clip_v':'V','negative_clip_v':'V','positive_rail_v':'V','negative_rail_v':'V'}
    measurement_views={k:('power_meter' if 'rail' in k else 'scope') for k in measurement_units}

    def private_measurement_targets(self):
        if self.difficulty not in ('L2', 'L4'):
            return []
        return [{'observation': {'reading_id': str(row['reading_id'])}, 'quantity': row['instrument']}
                for row in self._displayed
                if row['instrument'] == 'output_fundamental_v'
                and row.get('acquisition') in self._model.anomalies]

    def __init__(self,*,seed,output_dir,difficulty=None):
        super().__init__(seed=seed,output_dir=output_dir,difficulty=difficulty)
        self._model=Model(seed=seed,difficulty=self.difficulty)
        self._config=self._model.config
        self.frequency=1000.; self.amplitude=.02; self.power=True
        self.lock=None; self.validation=False; self.repairs=[]; self.acquisitions=[]; self.waveform={}
        self.validation_started=False

    def public_setup(self):
        from phybench.core.discovery_contract import help_observation, REMOVED_TOOLS
        names = ["help", "state_hypothesis", *getattr(self, "operations", ()),
                 "observe" if self.visual_only else "read_instruments", "submit"]
        return help_observation(self, {"tools": [name for name in names if name not in REMOVED_TOOLS]})

    def set_frequency(self,frequency_hz):
        def action():
            value=number(frequency_hz,100,50000,'frequency_hz')
            self.frequency=value
        return self._operation('set_frequency',{'frequency_hz':frequency_hz},action)

    def set_amplitude(self,amplitude_v):
        def action():
            self.amplitude=number(amplitude_v,.01,1.2,'amplitude_v')
        return self._operation('set_amplitude',{'amplitude_v':amplitude_v},action)

    def acquire_scope(self):
        def action():
            if not self.power:
                raise ValueError('power on before acquisition')
            wave=self._model.trace(self.frequency,self.amplitude)
            index=len(self.acquisitions)
            import numpy as np
            rng=np.random.default_rng([self.seed,index,5120231])
            from phybench.core.sparse_observation import sparse_fault
            if self.difficulty in ('L2','L4') and sparse_fault(self.seed, 'opamp_distortion_diagnosis', index):
                wave['output_fundamental_v']=round(wave['output_fundamental_v']+float(rng.choice([-1,1])*rng.uniform(*self._config['observation']['offset_magnitude_v'])),3)
                self._model.anomalies.append(index)
            rows=[self._record(key,wave[key],self.measurement_units[key],acquisition=index,
                              frequency_hz=self.frequency,amplitude_v=self.amplitude,validation=self.validation) for key in SCOPE]
            self.waveform=wave
            self.acquisitions.append({'index':index,'frequency':self.frequency,'amplitude':self.amplitude,
                                      'validation':self.validation,'ids':[r['reading_id'] for r in rows]})
            return {}
        return self._operation('acquire_scope',{},action)

    def measure_rails(self):
        def action():
            if not self.power:
                raise ValueError('power on before measuring supply rails')
            for name,key in [('positive_rail_v','positive'),('negative_rail_v','negative')]:
                self._record(name,round(self._model.parameters[key],2),'V',validation=self.validation)
        return self._operation('measure_rails',{},action)

    def acquire_step(self):
        def action():
            if not self.power:raise ValueError('power on before acquisition')
            for key,value in self._model.step_response().items():
                self._record(key,value,self.measurement_units[key],test_point='pre_feedback',dwell_s=.001)
        return self._operation('acquire_step',{},action)

    def power_off(self):
        def action():
            self.power=False
        return self._operation('power_off',{},action)

    def power_on(self):
        def action():
            self.power=True
        return self._operation('power_on',{},action)

    def replace_module(self,module):
        def action():
            if module not in ('opamp','feedback','supply'):
                raise ValueError('unknown replaceable module')
            if self.power or self.validation_started or self.repairs:
                raise ValueError('power off and replace at most one module before validation')
            self._model.replace(module); self.repairs.append(module)
        return self._operation('replace_module',{'module':module},action)

    def start_validation(self):
        def action():
            if self.validation_started:
                raise ValueError('validation already started')
            self.validation=True
            self.validation_started=True
        return self._operation('start_validation',{},action)

    def submit(self,fault,positive_rail_v,negative_rail_v,inverse_gain_squared_coefficients,phase_time_constants_s=None,slew_rate_v_per_us=None,clipping_limits_v=None,measurements=None,reasoning=None):
        answer=dict(fault=fault,positive_rail_v=positive_rail_v,negative_rail_v=negative_rail_v,
                    inverse_gain_squared_coefficients=inverse_gain_squared_coefficients,phase_time_constants_s=phase_time_constants_s,
                    slew_rate_v_per_us=slew_rate_v_per_us,clipping_limits_v=clipping_limits_v,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return self._model.truth()

    def scene_state(self):
        return {'frequency_hz':self.frequency,'amplitude_v':self.amplitude,'power':self.power,
                'repairs':list(self.repairs),'waveform':copy.deepcopy(self.waveform),'instrument_records':copy.deepcopy(list(self._latest.values()))}

class OpampVisualLab(OpampLab):
    visual_only=True

def create_lab(*,seed,output_dir,difficulty=None):
    return OpampLab(seed=seed,output_dir=output_dir,difficulty=difficulty)

def create_visual_lab(*,seed,output_dir,difficulty=None):
    return OpampVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)

def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)

DEMO_SHOTS={'acquire_scope':('scope',),'measure_rails':('power_meter',),'replace_module':('circuit_board',)}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
