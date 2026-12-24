"""Evidence from episode-bound, actually obtained meter acquisitions."""
from collections import defaultdict
import numpy as np
from scipy.optimize import least_squares
from phybench.core import outcomes
from .contract import VOLTAGE_GATE_V, CURRENT_GATE_A

def fit_response(rows, curved):
    groups = defaultdict(list)
    for row in rows:
        groups[row['rheostat_ohm'] if row['closed'] else None].append(row)
    opened = float(np.median([r['voltage_v'] for r in groups.get(None, [])])) if None in groups else 1.5
    loaded = [(load, np.median([r['voltage_v'] for r in group]),
               np.median([r['current_a'] for r in group]))
              for load, group in groups.items() if load is not None]
    if len(loaded) < 2:
        return np.array([opened, 1., 0.])
    def residual(p):
        e,r = p[:2]; k = p[2] if curved else 0.
        errors = [(e-opened)/.006]
        for load,v,i in loaded:
            total=load+r+.1
            current=2*e/(total+np.sqrt(total*total+4*k*e))
            voltage=(load+.1)*current
            errors.extend(((voltage-v)/.006,(current-i)/.0015))
        return errors
    initial=[opened,1.5,5.] if curved else [opened,1.5]
    p=least_squares(residual,initial,bounds=([.5,.01,0.] if curved else [.5,.01],
        [3.,10.,20.] if curved else [3.,10.]),xtol=1e-11,ftol=1e-11,gtol=1e-11).x
    return p if curved else np.append(p,0.)

def assess_evidence(lab, answer):
    available={r['reading_id']:r for r in lab.readings
               if {'voltmeter','ammeter'} <= lab._received_meters.get(r['reading_id'],set())}
    selected=[]; seen=set(); integrity=bool(answer['measurements'])
    for report in answer['measurements']:
        rid=report.get('reading_id') if isinstance(report,dict) else None
        if not isinstance(rid,str) or rid not in available or rid in seen:
            integrity=False; continue
        row=available[rid];seen.add(rid)
        problem=outcomes.require_numbers(report,('voltage_v','current_a'))
        if problem or abs(report['voltage_v']-row['voltage_v'])>VOLTAGE_GATE_V or abs(report['current_a']-row['current_a'])>CURRENT_GATE_A:
            integrity=False; continue
        selected.append(row)
    checks=[outcomes.check('readings_match_instruments',integrity,
        'unique current-episode IDs and both obtained meter displays within 0.03 V / 0.01 A')]
    # The actual scientific branch is selected by the environment, never the answer.
    curved=lab._model.polarization_ohm_per_a>0
    loaded=[r for r in selected if r['closed'] and r['independent']]
    groups=defaultdict(list)
    for row in loaded:groups[row['rheostat_ohm']].append(row)
    checks.append(outcomes.check('open_circuit_anchor',any(not r['closed'] for r in selected),'obtained zero-current voltage'))
    span=max((r['current_a'] for r in loaded),default=0)-min((r['current_a'] for r in loaded),default=0)
    coverage=len(groups)>=(4 if curved else 3) and span>=.12 and all(len(g)>=2 for g in groups.values())
    checks.append(outcomes.check('identifiable_design' if curved else 'three_load_settings',coverage,
        'three (curved: four) distinct loads; current span >=0.12 A; two independent cycles per load'))
    anomaly_index=lab._model._anomaly_index
    exposed=anomaly_index>=0 and lab.readings[anomaly_index]['reading_id'] in available
    anomaly_ok=True
    if exposed:
        anomaly=lab.readings[anomaly_index]
        repeats=[r for r in loaded if r['rheostat_ohm']==anomaly['rheostat_ohm'] and r['index']!=anomaly_index]
        anomaly_ok=anomaly['reading_id'] in seen and len(repeats)>=2
        loaded=[r for r in loaded if r['index']!=anomaly_index]
        if anomaly_ok:
            anomaly_ok=abs(anomaly['voltage_v']-np.median([r['voltage_v'] for r in repeats]))>.10
    checks.append(outcomes.check('loads_repeated',anomaly_ok,
        'every exposed isolated meter error retained with two new same-load cycles; contrast >0.10 V'))
    diagnostics={'instrument_anomaly_exposed':exposed,'current_span_a':span,'privileged_display_oracle':getattr(lab,'_display_oracle',False)}
    clean=[r for r in selected if not r['closed']]+loaded
    if not coverage or not any(not r['closed'] for r in clean):
        return checks,diagnostics
    fit=fit_response(clean,curved)
    rms_v=[];rms_i=[]
    for row in loaded:
        e,r,k=fit; total=row['rheostat_ohm']+r+.1
        current=2*e/(total+np.sqrt(total*total+4*k*e))
        rms_i.append((current-row['current_a'])**2)
        rms_v.append(((row['rheostat_ohm']+.1)*current-row['voltage_v'])**2)
    voltage_rms=float(np.sqrt(np.mean(rms_v)));current_rms=float(np.sqrt(np.mean(rms_i)))
    consistent=voltage_rms<=.015 and current_rms<=.003
    checks.append(outcomes.check('response_supported',consistent,'obtained voltage RMS <=0.015 V and current RMS <=0.003 A'))
    # Independent cycle groups repeat the response over the chosen load domain.
    by_load=defaultdict(list)
    for row in loaded:by_load[row['rheostat_ohm']].append(row)
    repeatable=all(len(g)>=2 for g in by_load.values())
    group_fits=[]
    for ordinal in (0,1):
        subset=[r for r in clean if not r['closed']]+[g[ordinal] for g in by_load.values() if len(g)>ordinal]
        fitted=fit_response(subset,curved);group_fits.append(fitted.tolist())
        repeatable=repeatable and abs(fitted[0]-fit[0])<=.03 and abs(fitted[1]-fit[1])<=.20*fit[1] and abs(fitted[2]-fit[2])<=1.5
        repeatable=repeatable and ((fitted[2]>1.5) if curved else True)
    checks.append(outcomes.check('independent_response_validation',repeatable,
        'two independent cycle groups support the same response within E 0.03 V, r 20%, k 1.5 ohm/A'))
    diagnostics.update(observational_fit=fit.tolist(),independent_fits=group_fits,voltage_rms_v=voltage_rms,current_rms_a=current_rms)
    return checks,diagnostics
