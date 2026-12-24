"""Initial identification and fresh post-intervention electrical response."""
import math
import numpy as np
from scipy.optimize import least_squares
from itertools import combinations
from phybench.core.outcomes import check
from .model import METER_OHM, REFERENCE_OHM, nominal_resistance
from phybench.robot_free.evidence_receipts import received


def verify(lab, answer):
    try:
        resistance = float(answer['resistance_ohm'])
        capacitance = float(answer['capacitance_uf']) * 1e-6
        leakage = float(answer['leakage_us']) * 1e-6
    except (KeyError, ValueError, TypeError):
        return [check('initial_electrical_evidence', False)]
    if capacitance <= 0 or resistance <= 0 or leakage < 0:
        return [check('initial_electrical_evidence', False)]
    groups = {}
    for row in lab.records:
        if all(received(lab, rid) for rid in row['ids']):
            groups.setdefault(row['cycle_id'], []).append(row)
    def usable(rows):
        positive = [r for r in rows if r['elapsed_s'] > 0]
        return (rows[0]['elapsed_s'] == 0 and len({r['elapsed_s'] for r in positive}) >= 3
                and max(r['capacitor_v'] for r in rows)-min(r['capacitor_v'] for r in rows) >= .2)
    initial = [rows for rows in groups.values() if rows[0]['before_repair'] and usable(rows)]
    displayed = {r['reading_id']: r for r in lab._displayed}
    rgood = any(received(lab, r['reading_id']) and r.get('before_repair') and r.get('selection') == 'device'
                and abs(displayed[r['reading_id']]['value']/resistance - 1) <= .03 for r in lab.resistance_records)
    def errors(rows, r, c, g, offset):
        zero = rows[0]['capacitor_v'] - offset
        conductance = 1/r + g + 1/METER_OHM
        return np.array([point['capacitor_v'] - (
            (point['supply_v'] if point['mode']=='charge' else 0)/r/conductance
            + (zero-(point['supply_v'] if point['mode']=='charge' else 0)/r/conductance)
            * math.exp(-point['elapsed_s']*conductance/c) + offset) for point in rows[1:]])
    reference = [rows for rows in initial if rows[0]['selection']=='reference' and rows[0]['mode']=='charge']
    device = [rows for rows in initial if rows[0]['selection']=='device' and rows[0]['mode']=='charge']
    discharge = [rows for rows in initial if rows[0]['selection']=='device' and rows[0]['mode']=='discharge']
    candidates = device + discharge
    offset = float(np.median([r[0]['capacitor_v'] for r in reference+device])) if reference+device else 0.
    isolated = [displayed[r['reading_id']]['value'] for r in lab.resistance_records
                if r.get('before_repair') and r.get('selection')=='device' and received(lab,r['reading_id'])]
    observed_r = float(np.median(isolated)) if isolated else resistance
    # Search parameters compatible with the public report precision, using only
    # acquired displays. Scaling keeps the microS/microF fit well conditioned.
    lower = [capacitance*1e6/1.05, max(0.,leakage*1e6-2.), 0.]
    upper = [capacitance*1e6/.95, leakage*1e6+2., 30000.]
    best = None
    for ref in reference:
        for first, second in combinations(candidates,2):
            if first not in device and second not in device:
                continue
            curves = (ref, first, second)
            def objective(x):
                c,g,contact=x[0]*1e-6,x[1]*1e-6,x[2]
                return np.concatenate([errors(rows, REFERENCE_OHM if rows is ref else observed_r+contact,
                                              c,g,offset) for rows in curves])
            try:
                fit=least_squares(objective, [capacitance*1e6,leakage*1e6,1000.],
                                  bounds=(lower,upper), x_scale=[1000.,10.,10000.],
                                  ftol=1e-10,xtol=1e-10,gtol=1e-10)
            except (ValueError, OverflowError, FloatingPointError):
                # Finite but unphysical reports must fail support, not abort an episode.
                continue
            maximum=float(np.max(np.abs(objective(fit.x))))
            if best is None or maximum<best[0]:
                best=(maximum,fit.x)
    shared_ok = best is not None and best[0]<=.003
    fitted_c, fitted_g, shared_contact = best[1] if best else (capacitance*1e6,leakage*1e6,0.)
    device_ok = [rows for rows in device if max(abs(errors(rows,observed_r+shared_contact,
                            fitted_c*1e-6,fitted_g*1e-6,offset)))<=.003]
    discharge_ok = any(max(abs(errors(rows,observed_r+shared_contact,fitted_c*1e-6,
                                      fitted_g*1e-6,offset)))<=.003 for rows in discharge)
    initial_ok = rgood and shared_ok and bool(device_ok)
    repairs = len(lab.repairs)
    final = [rows for rows in groups.values() if rows[0].get('repair_revision', 0) == repairs
             and rows[0]['selection'] == 'device' and usable(rows)
             and (repairs > 0 or rows not in device_ok[:1])]
    # A healthy curve may use any parameter in the declared operating range.
    # This is an observation-support check; actual repair truth is checked separately.
    def healthy(rows):
        nominal=nominal_resistance(lab.seed)
        def objective(x):
            return errors(rows,nominal*x[0],x[1]*1e-6,x[2]*1e-6,x[3])
        fit=least_squares(objective,[1.,1000.,.01,0.],
                          bounds=([.97,950.,0.,-.001],[1.03,1050.,.05,.001]),
                          x_scale=[1.,1000.,.05,.001])
        return max(abs(objective(fit.x)))<=.003
    final_ok = any(healthy(rows) for rows in final)
    return [check('initial_parameters_supported', initial_ok,
                  'one observed fit within reported R 3%, C 5%, leakage 2 microS supports reference and device curves; max residual <=0.003 V'),
            check('initial_dynamics_corroborated', shared_ok and (len(device_ok)>=2 or (bool(device_ok) and discharge_ok)),
                  'reference and two independent device curves share fitted C, leakage and connector resistance; max residual <=0.003 V'),
            diagnosis_support(lab, answer, reference, offset, shared_contact, initial_ok and shared_ok, fitted_c),
            check('fresh_final_response', final_ok, 'another device response after all repairs agrees with nominal operating dynamics')] + [prospective(lab)] + fault_evidence(lab,answer, (observed_r,fitted_c*1e-6,fitted_g*1e-6,offset))

from .prediction_contract import PREDICTION_GUIDE


from phybench.core.prospective import event, validate_fields, verify_prediction

def validate_prediction(p):
    validate_fields(p,'capacitor_v',('cycle_id','elapsed_s'))

def events(lab):
    return [event(r['ids'][-1],str(r['cycle_id']),next(d['sequence'] for d in lab._displayed if d['reading_id']==r['ids'][-1]),
            'capacitor_v',dict(cycle_id=r['cycle_id'],elapsed_s=r['elapsed_s']),r['capacitor_v'],.003+.01*abs(r['supply_v']))
            for r in lab.records if all(received(lab,i) for i in r['ids'])]

def prospective(lab):
    def informative(basis,new,c):
        if len(new)<3 or max(e['value'] for e in new)-min(e['value'] for e in new)<.2:return False
        if any(e['conditions']['elapsed_s']<=0 for e in new):return False
        if len({e['conditions']['cycle_id'] for e in new})!=1:return False
        cycle=lab.cycles[new[0]['conditions']['cycle_id']]
        previous=[lab.cycles[e['conditions']['cycle_id']] for e in basis]
        return (cycle['sequence']>c['sequence'] and cycle['selection']=='device'
                and cycle['repair_revision']==len(lab.repairs)
                and all(cycle['mode']!=p['mode'] or abs(cycle['setting']-p['setting'])>=.5
                        for p in previous if p['selection']=='device'))
    return verify_prediction(lab,events(lab),informative)

def fault_evidence(lab,answer, fitted_parameters=None):
    from .evaluator import fault_set
    rows=[r for r in lab.records if r['before_repair'] and all(received(lab,i) for i in r['ids'])]
    # Discharge starts at a charged capacitor; only reset charge cycles measure zero.
    zeros=[r for r in rows if r['elapsed_s']==0 and r['mode']=='charge']
    device=[r for r in rows if r['selection']=='device' and r['mode']=='charge' and r['elapsed_s']>0]
    checks=[]
    if lab._model.anomaly_id is not None:
        bad=next((r for r in rows if lab._model.anomaly_id in r['ids']),None)
        comparisons=[r for r in rows if bad and r['cycle_id']!=bad['cycle_id']
                     and r['mode']==bad['mode'] and r['selection']==bad['selection']
                     and r['source_setting']==bad['source_setting'] and r['elapsed_s']==bad['elapsed_s']]
        checks.append(check('isolated_voltage_rechecked',bad is not None and len(comparisons)>=2
            and any(abs(a['capacitor_v']-b['capacitor_v'])<=.003
                    and abs(a['capacitor_v']-bad['capacitor_v'])>.02
                    for i,a in enumerate(comparisons) for b in comparisons[i+1:]),
            'original anomalous sample and two independent reset-cycle repetitions'))
    if isinstance(answer, dict):
        faults=fault_set(answer.get('fault_type')) or set()
        zero_values=[r['capacitor_v'] for r in zeros]
        offset=float(np.median(zero_values)) if zero_values else 0.
        if 'sensor_offset' in faults:
            checks.append(check('sensor_offset_supported',len(zero_values)>=2 and abs(offset)>.015
                and max(zero_values)-min(zero_values)<.005,'persistent reset-zero displacement identifies sensor offset'))
        if 'poor_contact' in faults:
            r=float(answer['resistance_ohm']);c=float(answer['capacitance_uf'])*1e-6;g=float(answer['leakage_us'])*1e-6
            if fitted_parameters is not None:r,c,g,offset=fitted_parameters
            errors={}
            for p in device:
                steady=p['supply_v']/r/(1/r+g+1/METER_OHM)
                expected=steady*(1-math.exp(-p['elapsed_s']*(1/r+g+1/METER_OHM)/c))+offset
                errors.setdefault(p['cycle_id'],[]).append(abs(expected-p['capacitor_v']))
            checks.append(check('contact_branch_supported',sum(max(v)>.015 for v in errors.values())>=2,
                'two device cycles refute isolated-resistor dynamics after accounting for capacitance, leakage and offset'))
        if 'capacitor_leakage' in faults:
            reference=[r for r in rows if r['selection']=='reference' and r['mode']=='charge' and r['elapsed_s']>=100]
            attenuated=[r for r in device if r['elapsed_s']>=100
                        and r['supply_v']-(r['capacitor_v']-offset)>.08]
            checks.append(check('leakage_steady_supported',bool(reference)
                and all(p['supply_v']-(p['capacitor_v']-offset)>.08 for p in reference)
                and len({r['cycle_id'] for r in attenuated})>=2,
                'reference bypass and two independent device cycles show persistent late attenuation'))
    return checks


def diagnosis_support(lab, answer, reference, offset, contact, dynamics_supported, fitted_capacitance_uf):
    """Check labels against acquired quantities, independently of hidden fault truth."""
    from .evaluator import fault_set
    # Selection metadata lives in resistance_records on older recorded displays.
    ids = {r['reading_id'] for r in lab.resistance_records if r['before_repair'] and r['selection']=='device'}
    isolated = [r['value'] for r in lab._displayed if r['reading_id'] in ids and received(lab,r['reading_id'])]
    late = [p for curve in reference for p in curve if p['elapsed_s']>=100 and p['capacitor_v']-offset>0]
    if not isolated or not late or not dynamics_supported:
        return check('fault_set_supported', False, 'initial diagnosis needs isolated resistance and shared dynamic evidence')
    leakage_us = float(np.median([(p['supply_v']/(p['capacitor_v']-offset)-1)/REFERENCE_OHM*1e6
                                  -1e6/METER_OHM for p in late]))
    faults = set()
    if abs(float(np.median(isolated))/nominal_resistance(lab.seed)-1)>.03: faults.add('resistor_drift')
    if fitted_capacitance_uf<950: faults.add('capacitance_loss')
    if leakage_us>1: faults.add('capacitor_leakage')
    if abs(offset)>.015: faults.add('sensor_offset')
    if contact>500: faults.add('poor_contact')
    return check('fault_set_supported', fault_set(answer.get('fault_type'))==faults,
                 'labels match acquired R deviation >3%, supported C <950 microF, reference leakage >1 microS, reset offset >0.015 V and common contact >500 ohm')
