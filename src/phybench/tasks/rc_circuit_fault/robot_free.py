"""Instrumented RC charge/discharge experiments; targeted repair is irreversible per episode."""
from __future__ import annotations
from phybench.robot_free.obtained_readings import ObtainedLab
import copy
import math
import json
import numpy as np
from phybench.robot_free.measured_lab import number
from phybench.robot_free.measured_lab import MeasuredLab
from .model import RCModel,FAULT_TYPES,METER_OHM,REFERENCE_OHM,NOMINAL_C_F,nominal_resistance
from .contract import SCIENTIFIC_PROMPT,INSTRUMENT_HELP,SUBMIT_CONTRACT

VISUAL_VIEWS=('overview','voltmeter','resistance_meter','circuit','instruments')


class RCCircuitFaultLab(ObtainedLab):
    def private_measurement_targets(self):
        from .measurement_targets import private_measurement_targets
        return private_measurement_targets(self)

    task_id='rc_circuit_fault'
    difficulties=('L1','L2','L3','L4')
    views=VISUAL_VIEWS
    instrument_views=('voltmeter','resistance_meter','circuit')
    operations=('reset_capacitor','select_resistor','set_source','start_cycle','wait',
                'replace_component','start_validation')
    measurement_units={'resistance_ohm':'ohm','supply_v':'V','capacitor_v':'V','elapsed_s':'s'}
    measurement_views={name:('resistance_meter' if name=='resistance_ohm' else 'voltmeter')
                       for name in measurement_units}

    def __init__(self,**kwargs):
        super().__init__(**kwargs)
        self._model=RCModel(self.seed,self.difficulty)
        self._config=self._model.config
        self.selection='device'
        self.source_setting=3.
        self.voltage=0.
        self.phase='calibration'
        self.cycle=None
        self.cycles=[]
        self.records=[]
        self.repairs=[]
        self.resistance_records=[]

    def public_setup(self):
        return dict(goal=SCIENTIFIC_PROMPT,instrument_manual=INSTRUMENT_HELP,submission=SUBMIT_CONTRACT,
                    nominal_device_resistance_ohm=nominal_resistance(self.seed),reference_resistance_ohm=REFERENCE_OHM,
                    nominal_capacitance_uf=1000.,voltmeter_input_ohm=METER_OHM,source_range_v=[1.,5.],
                    voltage_resolution_v=.001,time_resolution_s=.1,resistance_resolution_ohm=1.,maximum_tool_requests=200)

    def _r(self):
        return self._model.r if self.selection=='device' else REFERENCE_OHM

    def _isolated(self):
        if self.cycle is not None or abs(self.voltage)>.01:
            raise ValueError('reset and isolate the capacitor first')

    def reset_capacitor(self):
        def action():
            self.voltage=self._model.response(100.,0.,self.voltage,5.)
            self.cycle=None
            self._record('capacitor_v',self._model.voltage_display(self.voltage),'V',condition='reset')
        return self._operation('reset_capacitor',{},action)

    def select_resistor(self,selection):
        def action():
            self._isolated()
            if selection not in ('device','reference'):
                raise ValueError('select device or reference')
            self.selection=selection
            r=self._record('resistance_ohm',round(self._r()),'ohm',selection=selection,phase=self.phase)
            self.resistance_records.append(dict(selection=selection,phase=self.phase,
                reading_id=r['reading_id'],before_repair=not self.repairs))
        return self._operation('select_resistor',dict(selection=selection),action)

    def set_source(self,voltage_v):
        def action():
            self._isolated()
            self.source_setting=number(voltage_v,1.,5.,'voltage_v')
            self._record('supply_v',round(self.source_setting*self._model.source_gain,3),'V')
        return self._operation('set_source',dict(voltage_v=voltage_v),action)

    def _snapshot(self,suspect=False):
        c=self.cycle
        row=dict(cycle_id=c['id'],phase=c['phase'],mode=c['mode'],selection=c['selection'],
                 source_setting=c['setting'],time=c['time'],before_repair=c['before_repair'],repair_revision=c['repair_revision'])
        ids=[]
        for instrument,value,unit in (
                ('elapsed_s',round(c['time'],1),'s'),
                ('supply_v',round(c['supply'],3),'V'),
                ('capacitor_v',self._model.voltage_display(self.voltage,suspect=suspect),'V')):
            r=self._record(instrument,value,unit,cycle_id=c['id'],mode=c['mode'],selection=c['selection'])
            ids.append(r['reading_id'])
            row[instrument]=value
            if instrument=='capacitor_v' and suspect:
                self._model.anomaly_id=r['reading_id']
        row['ids']=ids
        self.records.append(row)

    def start_cycle(self,mode):
        def action():
            if mode not in ('charge','discharge'):
                raise ValueError('mode must be charge or discharge')
            if mode=='charge':
                self._isolated()
            elif self.voltage<.1:
                raise ValueError('charge the capacitor before starting discharge')
            c=dict(sequence=self._sequence,id=len(self.cycles),mode=mode,selection=self.selection,phase=self.phase,
                   setting=self.source_setting,supply=self.source_setting*self._model.source_gain,
                   initial=self.voltage,time=0.,r=self._r()+(self._model.contact_ohm if self.selection=='device' else 0.),before_repair=not self.repairs,repair_revision=len(self.repairs))
            self.cycles.append(c)
            self.cycle=c
            self._snapshot()
            return {'cycle_id':c['id'],'mode':mode}
        return self._operation('start_cycle',dict(mode=mode),action)

    def wait(self,seconds):
        def action():
            dt=number(seconds,0.,300.,'seconds')
            if abs(dt*10-round(dt*10))>1e-7:raise ValueError('seconds must be a multiple of 0.1')
            if self.cycle is None:
                raise ValueError('start a charge or discharge cycle first')
            c=self.cycle
            c['time']=round(c['time']+dt,1)
            self.voltage=self._model.response(c['r'],c['supply'] if c['mode']=='charge' else 0.,c['initial'],c['time'])
            self._snapshot()
        return self._operation('wait',dict(seconds=seconds),action)

    def replace_component(self,component):
        def action():
            self._isolated()
            if self.phase!='calibration' or len(self.repairs)>=2 or component in self.repairs:
                raise ValueError('up to two distinct targeted repairs are allowed before validation')
            if component not in ('resistor','capacitor','sensor','contact'):
                raise ValueError('component must be resistor, capacitor, sensor or contact')
            if component=='resistor':
                self._model.r=self._model.nominal_r
            elif component=='sensor':
                self._model.sensor_offset=0.
            elif component=='contact':
                self._model.contact_ohm=0.
            else:
                self._model.c=NOMINAL_C_F
                self._model.leak_ohm=100_000_000.
                self._model.q=0.
            self.repairs.append(component)
            return {'replaced':component}
        return self._operation('replace_component',dict(component=component),action)

    def start_validation(self):
        def action():
            self._isolated()
            if self.phase!='calibration':
                raise ValueError('validation already started')
            self.phase='validation'
            return {'phase':self.phase}
        return self._operation('start_validation',{},action)

    def submit(self,fault_type,resistance_ohm,capacitance_uf,sensor_offset_v,contact_resistance_ohm,
               leak_current_coefficients,measurements=None,reasoning=None):
        answer=dict(fault_type=fault_type,resistance_ohm=resistance_ohm,capacitance_uf=capacitance_uf,
                    sensor_offset_v=sensor_offset_v,contact_resistance_ohm=contact_resistance_ohm,
                    leak_current_coefficients=leak_current_coefficients,measurements=measurements,reasoning=reasoning)
        def action():
            from .evaluator import validate_answer
            problem=validate_answer(answer)
            if problem:raise ValueError(problem)
            self._submitted_answer=copy.deepcopy(answer)
            return {'submitted':True}
        return self._operation('submit',answer,action)

    def truth(self):
        return {**self._model.initial,'anomaly_id':self._model.anomaly_id,
                'final_resistance_ohm':self._model.r,'final_capacitance_uf':self._model.c*1e6,
                'final_leakage_us':1e6/self._model.leak_ohm,
                'final_sensor_offset_v':self._model.sensor_offset,'final_contact_resistance_ohm':self._model.contact_ohm,
                'final_leak_current_coefficients':[1e6/self._model.leak_ohm,1e6*self._model.q]}

    def scene_state(self):
        return {'instrument_records':copy.deepcopy(list(self._latest.values())),
                'selection':self.selection,'mode':self.cycle['mode'] if self.cycle else 'isolated',
                'phase':self.phase,'nominal_resistance_ohm':nominal_resistance(self.seed),
                'replaced':list(self.repairs)}


class RCCircuitFaultVisualLab(RCCircuitFaultLab):
    visual_only=True


def create_lab(*,seed,output_dir,difficulty=None):
    return RCCircuitFaultLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def create_visual_lab(*,seed,output_dir,difficulty=None):
    return RCCircuitFaultVisualLab(seed=seed,output_dir=output_dir,difficulty=difficulty)


def reference_solve(lab):
    from .reference_agent import reference_solve as solve
    return solve(lab)

from .evaluator import evaluate_episode


# Current developer reference: fitted displays, current public final submission.
from phybench.robot_free.current_reference import current_reference as _current_reference
reference_solve = _current_reference(reference_solve)
