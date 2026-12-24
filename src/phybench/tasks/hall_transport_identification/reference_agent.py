"""Reference policy uses public observations; visual CPU hook is privileged."""
import numpy as np
from functools import lru_cache
from scipy.optimize import least_squares
from .physics import voltage, FAMILIES
def fit_rows(rows,families=FAMILIES):
    from .inference import fit_rows as fit,KEYS
    estimate=fit(rows,families)['selected']
    result=dict(zip(KEYS,map(float,estimate['parameters'])),carrier_family=estimate['family'])
    result.setdefault('density_middle',0.);result.setdefault('mobility_middle',0.)
    return result


def reference_solve(lab, *, alternative=False):
    numerical=lab.help()['observation']['numeric_readings_available'];records=[];data=[]
    def call(name,**kwargs):
        result=getattr(lab,name)(**kwargs)
        if not result['success']:raise RuntimeError(name+': '+result['message'])
        rows=result.get('observation',{}).get('readings',[])
        if not numerical:
            oracle={r['reading_id']:r for r in lab.reference_readings()};rows=[oracle[r['reading_id']] for r in rows]
        records.extend(rows);return {r['instrument']:r['value'] for r in rows}
    def take():
        readings = [call('acquire') for _ in range(5)]
        return {name: float(np.median([row[name] for row in readings])) for name in readings[0]}
    # No hypothesis order is imposed by the public contract.
    current=.8 if alternative else 1.
    call('set_current',current_ma=current)
    for b in ([0,.1,-.1,.5,-.5,.9,-.9,1.4,-1.4,1.9,-1.9] if alternative else [0,.12,-.12,.4,-.4,.8,-.8,1.3,-1.3,2,-2]):
        call('set_field',field_t=b);v=take()
        data.append(tuple(v[k] for k in ('field_t','current_ma','longitudinal_mv','transverse_mv')))
    call('set_current',current_ma=-current)
    for b in ([.5,-.5] if alternative else [.4,-.4]):
        call('set_field',field_t=b);v=take();data.append(tuple(v[k] for k in ('field_t','current_ma','longitudinal_mv','transverse_mv')))
    params=fit_rows(tuple(data));target=1.7 if alternative else 1.65
    vx,vy=voltage(target,-current,**params)
    call('state_hypothesis',statement='The selected classical tensor explains both polarities.',prediction='Validate both voltages at a fresh field.')
    call('commit_prediction',field_t=target,current_ma=-current,longitudinal_mv=float(vx),transverse_mv=float(vy))
    call('set_field',field_t=target);take()

    result=lab.submit(**params,measurements=[{k:r[k] for k in ('reading_id','instrument','value','unit')} for r in records],reasoning='Joint public-record fit with original/repeat evidence and prospectively validated fresh condition.')
    if not result['success']:raise RuntimeError(result['message'])
    return lab.submitted_answer
