"""Independent reference-current calibration, causal repair and held-out validation."""
from __future__ import annotations
import copy
import numpy as np
from phybench.robot_free.measured_lab import MeasuredLab, number
from .model import AmmeterModel,RANGES,REFERENCE_OHM,RG_OHM,IG_A,FAULTS,nominal_shunt,infer_shunt
from phybench.robot_free.obtained_readings import ObtainedLab
from .contract import PROMPT, INSTRUMENT_HELP, SUBMIT_CONTRACT
from .evaluator import evaluate_episode, validate_answer

VISUAL_VIEWS=('overview','instruments','ammeter','deflection_meter','reference_meter','shunts')


class AmmeterCalibrationFaultLab(ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id='ammeter_calibration_fault'
    difficulties=('L1','L2','L3','L4')
    measurement_units = {'deflection_div': 'div', 'reference_v': 'V'}
    measurement_views = {'deflection_div': 'deflection_meter', 'reference_v': 'reference_meter'}
    views=VISUAL_VIEWS
    instrument_views=('ammeter','deflection_meter','reference_meter','shunts')
    operations=('select_range','set_source','disconnect_source','adjust_zero','replace_shunt','start_validation')

    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self._model=AmmeterModel(self.seed,self.difficulty)
        self._config=copy.deepcopy(self._model.config)
        self.range_name='low';self.source_v=0.;self.phase='calibration'
        self.records=[];self.repairs=[];self.revision=0

    def public_setup(self):
        return {'objective':PROMPT, 'instruments':INSTRUMENT_HELP, 'submission':SUBMIT_CONTRACT,
                'ranges_a':dict(RANGES), 'scale_divisions':100, 'minor_division':1.,
                'movement_full_scale_a':IG_A, 'movement_resistance_ohm':RG_OHM,
                'reference_resistance_ohm':REFERENCE_OHM, 'fault_types':list(FAULTS),
                'max_repairs':2, 'call_budget':200}

    def _snapshot(self):
        index=len(self._displayed)
        voltage,div=self._model.display(self.source_v,self.range_name,index)
        d=self._record('deflection_div',div,'div',range_name=self.range_name,phase=self.phase)
        if self._model.anomaly_id == str(index):
            self._model.anomaly_id = d['reading_id']
        v=self._record('reference_v',voltage,'V',range_name=self.range_name,phase=self.phase)
        self.records.append({'deflection_id':d['reading_id'],'voltage_id':v['reading_id'],
                             'deflection':div,'reference_v':voltage,'range_name':self.range_name,
                             'source_setting':self.source_v,'phase':self.phase,'revision':self.revision})

    def select_range(self,range_name):
        def action():
            if not isinstance(range_name,str) or range_name not in RANGES:
                raise ValueError('range_name must be low or high')
            if self.source_v!=0:
                raise ValueError('disconnect the source before selecting a range')
            self.range_name=range_name
            self._snapshot()
        return self._operation('select_range',{'range_name':range_name},action)

    def set_source(self,voltage_v):
        def action():
            value=number(voltage_v,.01,3.,'voltage_v')
            if self.source_v!=0:
                raise ValueError('disconnect before acquiring an independent energized measurement')
            current,_=self._model.circuit(value,self.range_name)
            if current>RANGES[self.range_name]*.9:
                raise ValueError('the current protection limit would be exceeded')
            self.source_v=round(value,4)
            self._snapshot()
        return self._operation('set_source',{'voltage_v':voltage_v},action)

    def disconnect_source(self):
        def action():
            self.source_v=0.
            self._snapshot()
        return self._operation('disconnect_source',{},action)

    def _repair_allowed(self):
        if self.phase!='calibration' or self.source_v!=0:
            raise ValueError('repairs require a disconnected source before validation')
        if len(self.repairs)>=2:
            raise ValueError('repair resource limit reached')

    def adjust_zero(self,correction_div):
        def action():
            value=number(correction_div,-12,12,'correction_div')
            self._repair_allowed()
            self._model.zero+=value;self.revision+=1
            self.repairs.append({'kind':'zero','correction_div':value})
            self._snapshot()
        return self._operation('adjust_zero',{'correction_div':correction_div},action)

    def replace_shunt(self,range_name,resistance_ohm):
        def action():
            if not isinstance(range_name,str) or range_name not in RANGES:
                raise ValueError('range_name must be low or high')
            value=number(resistance_ohm,.15,2.,'resistance_ohm')
            self._repair_allowed()
            self._model.shunts[range_name]=value;self._model.nonlinear[range_name]=0.;self.revision+=1
            self.repairs.append({'kind':'shunt','range_name':range_name,'resistance_ohm':value})
            self._snapshot()
        return self._operation('replace_shunt',{'range_name':range_name,'resistance_ohm':resistance_ohm},action)

    def start_validation(self):
        def action():
            if self.source_v!=0 or self.phase!='calibration':
                raise ValueError('disconnect the source and start validation only once')
            self.phase='validation'
            return {'phase':self.phase}
        return self._operation('start_validation',{},action)

    def submit(self,fault_type,zero_offset_div,low_shunt_ohm,high_shunt_ohm,response_coefficients,
               measurements=None,reasoning=None):
        answer=dict(fault_type=fault_type,zero_offset_div=zero_offset_div,
                    low_shunt_ohm=low_shunt_ohm,high_shunt_ohm=high_shunt_ohm,
                    response_coefficients=response_coefficients,measurements=measurements,reasoning=reasoning)
        def action():
            problem=validate_answer(answer)
            if problem: raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return {'fault_type':self._model.fault,'zero_offset_div':self._model.original_zero,
                'low_shunt_ohm':self._model.original_shunts['low'],
                'high_shunt_ohm':self._model.original_shunts['high'],
                'final_zero_div':self._model.zero,'final_shunts':dict(self._model.shunts),
                'original_response':{name:self._model.coefficients(name,original=True) for name in RANGES},
                'anomaly_id':self._model.anomaly_id}


    def scene_state(self):
        return {'switch_closed':self.source_v>0,'rheostat_fraction':self.source_v/3,
                'current_a':(float(self._latest.get('deflection_div',{}).get('value',0.0))/100.0*RANGES[self.range_name]),'voltage_v':float(self._latest.get('reference_v',{}).get('value',0.0)),'range_name':self.range_name,
                'phase':self.phase,'revision':self.revision,
                'shunt_labels':{name:next((r['resistance_ohm'] for r in reversed(self.repairs)
                    if r['kind']=='shunt' and r['range_name']==name),nominal_shunt(name)) for name in RANGES},
                'instrument_records':copy.deepcopy(list(self._latest.values()))}


class AmmeterCalibrationFaultVisualLab(AmmeterCalibrationFaultLab):
    visual_only=True


def create_lab(*,seed,output_dir,difficulty=None):
    return AmmeterCalibrationFaultLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def create_visual_lab(*,seed,output_dir,difficulty=None):
    return AmmeterCalibrationFaultVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def reference_solve(lab):
    """Display-only robust fit; visual path is a privileged CPU oracle, not pixel reading."""
    from scipy.optimize import least_squares
    def call(name,**kwargs):
        before=len(lab.reference_readings())
        response=getattr(lab,name)(**kwargs)
        if not response['success']: raise RuntimeError(response['message'])
        rows=lab.reference_readings()[before:] if lab.visual_only else response['observation']['readings']
        return {r['instrument']:r['value'] for r in rows}
    curves={}
    for name,maximum in [('low',.82),('high',2.45)]:
        call('select_range',range_name=name)
        data=[]
        for voltage in np.linspace(.08,maximum,7):
            for _ in range(3):
                row=call('set_source',voltage_v=float(voltage))
                data.append((row['reference_v']/REFERENCE_OHM/RANGES[name],row['deflection_div']))
                call('disconnect_source')
        x,y=np.array(data).T
        design=np.array([x**k for k in range(4)]).T
        fit=least_squares(lambda a:design@a-y,[0.,100.,0.,0.],loss='soft_l1',f_scale=.025)
        curves[name]=fit.x.tolist()
    zero=float(np.median([a[0] for a in curves.values()]))
    shunts={name:infer_shunt(name,curves[name][1]/100) for name in RANGES}
    from .evaluator import curve_error
    nonlinear=next((name for name in RANGES if curve_error(curves[name],curves[name][:2]+[0.,0.])>1.),None)
    fault=('nonlinear_'+nonlinear if nonlinear else 'zero_offset' if abs(zero)>1 else
           next((name+'_shunt' for name in RANGES if abs(curves[name][1]/100-1)>.05),'none'))
    if fault=='zero_offset': call('adjust_zero',correction_div=-zero)
    elif fault!='none':
        name=nonlinear or fault.split('_')[0]
        call('replace_shunt',range_name=name,resistance_ohm=nominal_shunt(name))
    return lab.submit(fault,zero,shunts['low'],shunts['high'],curves)

DEMO_SHOTS={'select_range': ('shunts', 'ammeter'), 'set_source': ('reference_meter', 'ammeter'), 'disconnect_source': ('ammeter',), 'adjust_zero': ('ammeter',), 'replace_shunt': ('shunts', 'ammeter'), 'start_validation': ('overview',)}


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
