"""Thermal identifiability and future-temperature validation from obtained displays."""
from collections import defaultdict
import numpy as np
from scipy.optimize import minimize_scalar
from phybench.core import outcomes
from phybench.core.prospective import event,validate_fields,verify_prediction
from .model import MIXING_TIME_CONSTANT_S

def obtained(lab):
    return [r for r in lab.readings if r['reading_id'] in getattr(lab,'_evidence_receipts',set())]

def fit_history(rows):
    room=[r['temperature_c'] for r in rows if r['place']=='calorimeter' and r['time_s'] is None]
    initial=[[r['temperature_c'] for r in rows if r['place']==p and r['time_s'] is None] for p in ('acid','base')]
    groups=defaultdict(list)
    for r in rows:
        if r['place']=='calorimeter' and r['time_s'] is not None and r['time_s']>0:groups[r['time_s']].append(r['temperature_c'])
    if not room or not all(initial) or len(groups)<3:return None
    room=float(np.median(room));initial=float(np.mean([np.median(x) for x in initial]))
    times=np.array(sorted(groups));values=np.array([np.median(groups[t]) for t in times])
    def fit(k):
        cooling=np.exp(-k*times)
        basis=(cooling-np.exp(-times/MIXING_TIME_CONSTANT_S))/(1-k*MIXING_TIME_CONSTANT_S)
        baseline=room+(initial-room)*cooling
        rise=float(basis@(values-baseline)/(basis@basis))
        rms=float(np.sqrt(np.mean((values-baseline-rise*basis)**2)))
        return rms,rise
    result=minimize_scalar(lambda k:fit(k)[0],bounds=(0.,.012),method='bounded',options={'xatol':1e-12})
    k=float(result.x);rms,rise=fit(k)
    return dict(room_c=room,initial_c=initial,delta_t_k=rise,heat_loss_per_s=k,rms_c=rms)

def events(lab):
    return [event(r['reading_id'],str(r['time_s']),r['sequence'],'temperature_c',
        {'time_s':r['time_s']},r['temperature_c'],.15) for r in obtained(lab)
        if r['place']=='calorimeter' and r['time_s'] is not None and r['time_s']>0]

def validate_prediction(p):
    validate_fields(p,'temperature_c',('time_s',))
    value=p['conditions']['time_s']
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not 0<value<=10000:
        raise ValueError('time_s must be numeric within 0-10000 s')

def prospective(lab):
    available=events(lab)
    def informative(basis,new,commitment):
        prior=[e for e in available if e['sequence']<commitment['sequence']]
        return (len({e['conditions']['time_s'] for e in basis})>=3 and bool(prior)
            and all(e['conditions']['time_s']>=max(x['conditions']['time_s'] for x in prior)+30 for e in new))
    return verify_prediction(lab,available,informative)

def assess_evidence(lab,answer):
    available={r['reading_id']:r for r in obtained(lab)};seen=set();selected=[];integrity=bool(answer['measurements'])
    for report in answer['measurements']:
        rid=report.get('reading_id') if isinstance(report,dict) else None
        if not isinstance(rid,str) or rid not in available or rid in seen:
            integrity=False;continue
        row=available[rid];seen.add(rid)
        problem=outcomes.require_numbers(report,('temperature_c',))
        time=report.get('time_s')
        time_ok=(time is None and row['time_s'] is None) or (type(time) in (int,float) and time==row['time_s'])
        if problem or report.get('place')!=row['place'] or not time_ok or abs(report['temperature_c']-row['temperature_c'])>.10+1e-9:
            integrity=False;continue
        selected.append(row)
    checks=[outcomes.check('readings_match_instruments',integrity,'unique obtained reading IDs, exact place/time and temperature within 0.10 C')]
    times=sorted({r['time_s'] for r in selected if r['place']=='calorimeter' and r['time_s'] is not None and r['time_s']>0})
    baseline={r['place'] for r in selected if r['time_s'] is None}
    late=[t for t in times if t>=60]
    covered=baseline=={'acid','base','calorimeter'} and len(times)>=3 and min(times,default=100)>0 and min(times,default=100)<=30 and len(late)>=2 and late[-1]-late[0]>=30
    checks.append(outcomes.check('heat_loss_evidence',covered,'room/acid/base baseline, >=3 positive times, <=30 s and two >=60 s separated >=30 s'))
    anomaly_index=lab._model._anomaly_index
    exposed=anomaly_index is not None and lab.readings[anomaly_index]['reading_id'] in available
    clean=selected;contrast=True
    if exposed:
        anomaly=lab.readings[anomaly_index]
        repeats=[r for r in selected if r['place']=='calorimeter' and r['time_s']==anomaly['time_s'] and r['index']!=anomaly_index]
        contrast=anomaly['reading_id'] in {r['reading_id'] for r in selected} and len(repeats)>=2
        if contrast:contrast=abs(anomaly['temperature_c']-np.median([r['temperature_c'] for r in repeats]))>.5
        clean=[r for r in selected if r['index']!=anomaly_index]
    checks.append(outcomes.check('anomaly_contrast',contrast,'exposed anomaly retained with two new same-time readings, temperature difference >0.5 C'))
    fit=fit_history(clean) if covered else None
    checks.append(outcomes.check('heat_balance_fit',fit is not None and fit['rms_c']<=.12,'obtained Newton fit RMS <=0.12 C'))
    if fit is not None:
        enhanced=lab._model.heat_loss_per_s>.0025
        k=fit['heat_loss_per_s']
        checks.append(outcomes.check('cooling_range_supported', k>.0029 if enhanced else .0011<=k<=.0029,
            'fitted enhanced k>0.0029 /s; baseline within 0.0015-0.0025 /s plus 0.0004 /s uncertainty'))
    checks.append(prospective(lab))
    # Successful future evidence must be among the retained measurement rows too.
    retained_ids={r['reading_id'] for r in selected}
    full=events(lab)
    future=[e for e in full if e['id'] in retained_ids]
    class View:
        _predictions=getattr(lab,'_predictions',[])
    def informative(basis,new,c):
        prior=[e for e in full if e['sequence']<c['sequence']]
        return len({e['conditions']['time_s'] for e in basis})>=3 and bool(prior) and all(e['conditions']['time_s']>=max(x['conditions']['time_s'] for x in prior)+30 for e in new)
    checks.append(outcomes.check('forecast_report_retained',verify_prediction(View(),future,informative)['passed']))
    return checks,dict(instrument_anomaly_exposed=exposed,observational_fit=fit,privileged_display_oracle=getattr(lab,'_display_oracle',False))
