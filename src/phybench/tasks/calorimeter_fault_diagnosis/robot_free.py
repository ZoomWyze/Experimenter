"""Energy-conserving calorimeter and replaceable probe/insulation."""
import copy
import math
from phybench.robot_free.measured_lab import number
from phybench.robot_free.obtained_readings import ObtainedLab
from .contract import SCIENTIFIC_PROMPT,INSTRUMENT_HELP,SUBMIT_CONTRACT
from .model import CalorimeterFaultDiagnosisModel, advance, WATER_C, AMBIENT

VISUAL_VIEWS = ('overview','instruments','thermometer','reference_bath','power_meter','calorimeter')


class CalorimeterFaultDiagnosisLab(ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id = 'calorimeter_fault_diagnosis'
    difficulties=('L1','L2','L3','L4')
    views = VISUAL_VIEWS
    instrument_views = ('thermometer','power_meter')
    operations = ('fill_water','reference_bath','set_heater','wait','replace_component','start_validation','add_solid')
    measurement_units = {'temperature':'degC','time':'s','mass':'g','power':'W'}
    measurement_views = {'temperature':'thermometer','time':'thermometer','mass':'power_meter','power':'power_meter'}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._model = CalorimeterFaultDiagnosisModel(seed=self.seed,difficulty=self.difficulty)
        self._config=self._model.config
        h = self._model.hidden
        self.quadratic=h['heat_loss_coefficients'][1]
        self.loss, self.tau = h['heat_loss_w_k'], h['probe_time_constant_s']
        self.mass, self.power, self.elapsed = 75.,0.,0.
        self.temperature = self.probe = AMBIENT
        self.mode, self.phase = 'water','diagnosis'
        self.run, self.solid_capacity = 0,0.
        self.records, self.repairs = [],[]

    def public_setup(self):
        return dict(goal=SCIENTIFIC_PROMPT,instrument_manual=INSTRUMENT_HELP,submission=SUBMIT_CONTRACT,ambient_temperature_c=20.,water_specific_heat_j_g_k=WATER_C,temperature_resolution_c=.02,water_mass_range_g=[50,150],heater_power_range_w=[0,20],maximum_tool_requests=200)

    def fill_water(self,mass_g):
        def action():
            mass = number(mass_g,50,150,'mass_g')
            if abs(mass*10-round(mass*10))>1e-7:raise ValueError('mass_g must be a multiple of 0.1')
            self.mass,self.power,self.elapsed = mass,0.,0.
            self.temperature = self.probe = AMBIENT
            self.mode,self.solid_capacity = 'water',0.
            self.run += 1
            self._acquire()
        return self._operation('fill_water',{'mass_g':mass_g},action)

    def reference_bath(self):
        def action():
            self.mode,self.probe,self.elapsed,self.power = 'bath',AMBIENT,0.,0.
            self.run += 1
        return self._operation('reference_bath',{},action)

    def set_heater(self,power_w):
        def action():
            power = number(power_w,0,20,'power_w')
            if abs(power*100-round(power*100))>1e-7:raise ValueError('power_w must be a multiple of 0.01')
            if self.mode != 'water':
                raise ValueError('fill water before heating')
            self.power = power
        return self._operation('set_heater',{'power_w':power_w},action)

    def _acquire(self):
        first = len(self._displayed)
        value=self._model.display(self.probe)
        anomaly=self._model.display_index-1 in self._model.anomalies
        for instrument,v in [('temperature',round(value,2)),('time',self.elapsed),('mass',self.mass),('power',self.power)]:
            self._record(instrument,v,self.measurement_units[instrument],sample_id=self.run,phase=self.phase)
        if anomaly:
            self._model.anomaly_id = self._displayed[first]['reading_id']
        self.records.append(dict(run=self.run,t=self.elapsed,mass=self.mass,power=self.power,mode=self.mode,
            value=round(value,2),phase=self.phase,solid=self.solid_capacity>0,anomaly=anomaly,repaired=bool(self.repairs),
            ids=[r['reading_id'] for r in self._displayed[first:]]))

    def wait(self,seconds):
        def action():
            dt = number(seconds,0,1800,'seconds')
            if dt!=int(dt):raise ValueError('seconds must be an integer')
            if self.mode=='bath':
                self.probe = 40+(self.probe-40)*math.exp(-dt/self.tau)
            else:
                capacity = self.mass*WATER_C+self._model.hidden['cup_heat_capacity_j_k']+self.solid_capacity
                actual, probe = advance(self.temperature,self.probe,dt,capacity,self.loss,self.tau,self.power,self.quadratic)
                if not 10<=actual<=60:
                    raise ValueError('requested heating exceeds the safe temperature range')
                self.temperature,self.probe = actual,probe
            self.elapsed += dt
            self._acquire()
        return self._operation('wait',{'seconds':seconds},action)

    def replace_component(self,component):
        def action():
            if component not in ('probe','insulation'):
                raise ValueError('component must be probe or insulation')
            if self.phase!='diagnosis' or self.repairs:
                raise ValueError('one replacement is allowed before validation')
            if component=='probe':
                self.tau = 3.
            else:
                self.loss = .08
                self.quadratic=0.
            self.repairs.append(component)
        return self._operation('replace_component',{'component':component},action)

    def start_validation(self):
        def action():
            if self.phase!='diagnosis':
                raise ValueError('validation already started')
            self.phase = 'validation'
        return self._operation('start_validation',{},action)

    def add_solid(self,mass_g,temperature_c):
        def action():
            mass = number(mass_g,50,50,'mass_g')
            temp = number(temperature_c,60,60,'temperature_c')
            if self.mode!='water' or self.solid_capacity or self.power or self.elapsed != 0 or self.temperature != AMBIENT:
                raise ValueError('use fresh ambient water with heater off')
            cap = self.mass*WATER_C+self._model.hidden['cup_heat_capacity_j_k']
            solid = mass/1000*self._model.hidden['solid_specific_heat_j_kg_k']
            self.temperature = (cap*self.temperature+solid*temp)/(cap+solid)
            self.solid_capacity = solid
            self.elapsed = 0.
        return self._operation('add_solid',dict(mass_g=mass_g,temperature_c=temperature_c),action)

    def submit(self,cup_heat_capacity_j_k,probe_time_constant_s,diagnosis,solid_specific_heat_j_kg_k,heat_loss_coefficients,measurements=None,reasoning=None):
        answer=dict(cup_heat_capacity_j_k=cup_heat_capacity_j_k,probe_time_constant_s=probe_time_constant_s,diagnosis=diagnosis,
                    solid_specific_heat_j_kg_k=solid_specific_heat_j_kg_k,heat_loss_coefficients=heat_loss_coefficients,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return dict(self._model.truth(),final_loss=self.loss,final_tau=self.tau,final_heat_loss_coefficients=[self.loss,self.quadratic])

    def scene_state(self):
        return dict(instrument_records=copy.deepcopy(list(self._latest.values())),temperature_c=self.probe,
            mode=self.mode,phase=self.phase,repairs=list(self.repairs),mass_g=self.mass,power_w=self.power)


class CalorimeterFaultDiagnosisVisualLab(CalorimeterFaultDiagnosisLab):
    visual_only = True


def create_lab(*,seed,output_dir,difficulty=None):
    return CalorimeterFaultDiagnosisLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def create_visual_lab(*,seed,output_dir,difficulty=None):
    return CalorimeterFaultDiagnosisVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)


from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
