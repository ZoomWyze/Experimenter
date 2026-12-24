"""Reliability judgments from repeated instrument displays, never injected flags.

Grouping uses instrument settings and displayed coordinates only. It neither
reads difficulty/seed nor imports evaluator-only fault selectors.
"""
import json
import importlib
from collections import defaultdict
import numpy as np
from .reference_review_extra import CUSTOM, supplement




def _review_config(task_id):
    package = 'phybench.tasks.' + task_id
    name = package + '.reference_review_config'
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name in (package, name):
            return None
        raise


def observation_review(lab, draft):
    task=lab.task_id
    config=_review_config(task)
    default_floor=getattr(config,'FLOOR',1e-6)
    event_keys=getattr(config,'EVENT_KEYS',None)
    upward_channel=getattr(config,'UPWARD_REPEAT_CHANNEL',None)
    display_instrument=getattr(config,'DISPLAY_INSTRUMENT',None)
    if task in ('gravity','cantilever_elasticity_identification'):
        if draft.get('observation_review'):return draft['observation_review']
        report=draft.get('measurement_assessment') or {}
        return dict(status='questioned' if report.get('anomaly_detected') else 'consistent',readings=report.get('affected_readings',[]))
    groups=defaultdict(list);selected={};circuit_model_review=False
    def add(key, row, value=None, quantity=None, observation=None, floor=None):
        if value is None:value=row['value']
        if not isinstance(value,(int,float,bool)):return
        quantity=quantity or row['instrument']
        observation=observation or {'reading_id':str(row['reading_id'])}
        entry=(float(value),observation,quantity,default_floor if floor is None else floor)
        groups[json.dumps([key,quantity],sort_keys=True,default=str)].append(entry)
    def remember(observation,quantity):selected[json.dumps([observation,quantity],sort_keys=True)]=dict(observation=observation,quantity=quantity)
    rows=getattr(lab,'_displayed',[])
    lookup={r['reading_id']:r for r in rows if 'reading_id' in r}
    if task in ('calorimeter_fault_diagnosis','venturi_meter_fault_diagnosis'):
        from .reference_recovery import calorimeter_review,venturi_review
        (calorimeter_review if task=='calorimeter_fault_diagnosis' else venturi_review)(lab,draft,remember)
        return dict(status='questioned' if selected else 'consistent',readings=list(selected.values()))
    if event_keys is not None:
        for event in getattr(lab,'events',[]):
            condition={k:event[k] for k in event_keys if k in event}
            ids=event.get('reading_ids',event.get('ids',[]))
            for rid in ids:
                r=lookup[rid]
                coordinate={k:r[k] for k in ('point','window','mass_offset','band','sample_index','position_mm','time_s','peak') if k in r}
                add([condition,coordinate],r)
        if task=='membrane_transport_identification' and draft.get('parameters'):
            from phybench.tasks.membrane_transport_identification.model import advance
            constants=draft.get('response_model',{}).get('constants',{})
            names=('A','B','K','chi','tau')
            parameters=[constants[name] for name in names] if all(name in constants for name in names) else draft['parameters']
            residuals=[];state=0.;coupon=None
            histories={};history=[];previous_coupon=None
            for event in lab.events:
                if event['coupon']!=previous_coupon:
                    history=[];previous_coupon=event['coupon']
                history.append(tuple(sorted(event['condition'].items())))
                histories[event['index']]=(tuple(history),event.get('start_time'))
            history_counts=defaultdict(int);setting_counts=defaultdict(int)
            for history,start_time in histories.values():
                history_counts[(history,start_time)]+=1
                setting_counts[(history[-1],start_time)]+=1
            for event in lab.events:
                if event['coupon']!=coupon:state=0.;coupon=event['coupon']
                expected,state=advance(parameters,state,**event['condition'])
                # Compare repeated displays only when their complete histories
                # agree and the generic display group contains no other history.
                history,start_time=histories[event['index']]
                count=history_counts[(history,start_time)]
                if count>=3 and count==setting_counts[(history[-1],start_time)]:continue
                observed={lookup[rid]['instrument']:lookup[rid] for rid in event['ids']}
                for instrument,predicted in zip(('collection_mass','permeate_conductivity'),expected):
                    row=observed[instrument]
                    residuals.append((row['value']-float(predicted),row,instrument))
            centers={name:float(np.median([error for error,_,quantity in residuals if quantity==name]))
                     for name in ('collection_mass','permeate_conductivity')}
            spreads={name:float(np.median([abs(error-centers[name]) for error,_,quantity in residuals if quantity==name]))
                     for name in ('collection_mass','permeate_conductivity')}
            for error,row,quantity in residuals:
                if abs(error-centers[quantity])>max(.005,6.*spreads[quantity]):
                    remember({'reading_id':str(row['reading_id'])},quantity)
    elif task=='friction':
        for row in lab._static_observations:
            add([row['mass_g'],row['angle_deg']],row,int(row['moving']),'moving',floor=.1)
    elif task in ('circuit','calorimetry'):
        keys=('closed','rheostat_ohm') if task=='circuit' else ('place','mixed','time_s')
        q='voltage_v' if task=='circuit' else 'temperature_c'
        for r in lab._readings:add([r.get(k) for k in keys],r,r[q],q)
        if task=='circuit':
            response_model=draft.get('response_model')
            program=None
            if isinstance(response_model,dict):
                try:
                    from phybench.core.response_expression import Program
                    from phybench.core.discovery_contract import variables
                    program=Program(response_model,variables(task))
                    circuit_model_review=True
                except (TypeError,ValueError):
                    program=None
            c=response_model.get('constants',{}) if isinstance(response_model,dict) else {}
            e=c.get('emf_v',draft.get('emf_v',c.get('E')))
            ro=c.get('internal_resistance_ohm',draft.get('internal_resistance_ohm',c.get('r')))
            k=c.get('polarization_ohm_per_a',draft.get('polarization_ohm_per_a',c.get('k',0.0)))
            if program is not None or (e is not None and ro is not None):
                for r in lab._readings:
                    if not r.get('closed'):
                        continue
                    if program is not None:
                        predicted=program.run({'resistance_ohm':float(r['rheostat_ohm']), 'closed':1})['voltage_v']
                    else:
                        predicted=float(e)-float(ro)*float(r['current_a'])-float(k)*float(r['current_a'])**2
                    if abs(float(r['voltage_v'])-float(predicted))>0.08:
                        remember({'reading_id':str(r['reading_id'])},'voltage_v')
    elif task=='buffer_prep':
        for b in lab.beakers:
            init_burette=round(round(float(b['initial_reading_ml'])/.05)*.05,2)
            init_row={'value':b['initial_ph_display'],'instrument':'ph','reading_id':f"b{b['beaker_id']}:{b['sequence']}"}
            add([b['beaker_id'],init_burette,0],init_row,b['initial_ph_display'],'ph',dict(sample_id=b['beaker_id'],reading_index=0),.04)
            for i,r in enumerate(b['readings']):
                add([b['beaker_id'],r['burette_reading_ml'],r.get('water_ml',0)],r,r['ph_display'],'ph',dict(sample_id=b['beaker_id'],reading_index=i+1),.04)
    elif task=='titration':
        for s in lab.samples:
            for r in s['readings']:add([s['sample_id'],r['burette_reading_ml']],r,r['ph_display'],'ph',{'reading_id':r['reading_id']})
    elif task=='ammeter_calibration_fault':
        pass  # A joint fitted calibration also resolves two faults in one triplet.
    elif task=='calorimeter_fault_diagnosis':
        for e in lab.records:
            for rid in e['ids']:
                if lookup[rid]['instrument']=='temperature':add([e['run'],e['t']],lookup[rid])
    elif task=='gas_seal_diagnosis':
        for e in lab.records:
            if e['before_repair']:continue
            for rid in e['ids']:
                if lookup[rid]['instrument']=='pressure_kpa':add([e['hold_id'],e['time']],lookup[rid])
    elif task=='venturi_meter_fault_diagnosis':
        for e in lab.records:
            for rid in e['ids']:
                if lookup[rid]['instrument']=='working_pa':add([e.get('time'),e.get('flow'),e.get('phase'),e.get('repaired')],lookup[rid])
    elif task=='acid_base_liquid_liquid_extraction':
        for r in rows:add([r['contact_id'],r['phase']],r,r['a_mg'],'a_mg',floor=.01)
    elif task not in CUSTOM:
        # Context kept with each displayed value; compare only the same sample,
        # coordinates, control settings and repair phase.
        keys=('solution','sample_id','source','fraction_id','revision','wavelength_nm','range_name','phase','frequency_hz','resistance_ohm','validation','test_point','input_setting_v','condition','elapsed_s','voltage_v','addition_count','assay_volume_ml','x_fraction','strength','component','setting_ul','probe_id','residue_id')
        for r in rows:
            if 'instrument' not in r or 'value' not in r:continue
            if display_instrument is not None and r['instrument']!=display_instrument:continue
            add({k:r[k] for k in keys if k in r},r)
    supplement(lab,draft,remember,add)
    task_review = getattr(lab, 'supplement_reference_review', None)
    if callable(task_review):
        task_review(draft, remember)
    for group in groups.values():
        if task=='circuit' and circuit_model_review:
            continue
        if len(group)<3:continue
        values=np.array([r[0] for r in group]);median=float(np.median(values))
        if group[0][2] == upward_channel:
            floor = max(r[3] for r in group)
            baseline = float(np.min(values))
            for value, observation, quantity, _ in group:
                if value - baseline > floor:
                    remember(observation, quantity)
            continue
        # Repeated quantized mode tolerates multiple isolated sparse faults.
        distances=abs(values[:,None]-values[None,:]);counts=(distances<=max(r[3] for r in group)).sum(axis=1)
        if max(counts)>=2:median=float(np.median(values[distances[int(np.argmax(counts))]<=max(r[3] for r in group)]))
        floor=max(r[3] for r in group)
        # A stable majority must agree before any minority is questioned.
        stable=abs(values-median)<=floor
        if sum(stable)<2:continue
        for r,ok in zip(group,stable):
            if not ok:remember(r[1],r[2])
    # Judge each displayed reading independently. A discrepant neighbour does
    # not make an unchanged value unreliable, including clipped/zero values.
    return dict(status='questioned' if selected else 'consistent',readings=list(selected.values()))
