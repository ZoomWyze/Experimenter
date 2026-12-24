"""Observable optical evidence, independent of hidden difficulty and anomaly labels."""
from phybench.core.outcomes import check
from phybench.core.prospective import event, validate_fields, verify_prediction
from .prediction_contract import PREDICTION_GUIDE
from .model import WAVELENGTHS_NM,ANGLE_MIN_DEG,ANGLE_MAX_DEG
from .inference import KEYS,feasible,passes,resolve,separated,repeated_baseline_rejection

def validate_prediction(p):
    validate_fields(p,'refracted_angle_deg',KEYS)
    c=p['conditions']
    if c['wavelength_nm'] not in WAVELENGTHS_NM or c['incident_side'] not in ('air_to_medium','medium_to_air'):
        raise ValueError('use an available wavelength and incident direction')
    if not isinstance(c['incident_angle_deg'],(int,float)) or not ANGLE_MIN_DEG<=c['incident_angle_deg']<=ANGLE_MAX_DEG or not 0<=p['value']<=89.5:
        raise ValueError('incident angle must be 5-75 degrees; predicted transmission 0-89.5 degrees')

def events(lab):
    return [event(r['emission_id'],r['emission_id'],r['emission_sequence'],'refracted_angle_deg',
                  {k:r[k] for k in KEYS},r['displayed_refracted_angle_deg'],.8)
            for r in lab.measurements if r['displayed_refracted_angle_deg'] is not None]

def verify(lab,answer):
    rows=list({r['emission_id']:r for r in lab.measurements}.values())
    normal,excluded,resolved=resolve(rows)
    checks=[check('all_displayed_rays_resolved',resolved,'all received rays fit one Snell/Cauchy relation, excluding at most one emission identified by two later controls'),
            check('common_function_support',resolved and passes(feasible(normal,answer)),
                  'a common feasible function lies within the reported per-colour 2.5 percent and span max(.005,20 percent) tolerances')]
    for w in WAVELENGTHS_NM:
        selected=[r for r in normal if r['wavelength_nm']==w]
        informative=any(r['displayed_refracted_angle_deg'] is not None and r['incident_angle_deg']>=15 and r['displayed_refracted_angle_deg']>=5 for r in selected)
        checks.append(check(f'acquired_index_{w}',informative and any(separated(a,b) for j,a in enumerate(selected) for b in selected[j+1:]),'informative transmitted ray plus condition separated by 10 degrees or direction'))
    span=answer['cauchy_b_um2']*(1/.45**2-1/.65**2)
    checks.append(check('repeatable_dispersion',abs(span)<=.005+1e-10 or resolved and repeated_baseline_rejection(normal),
                        'a reported blue-red span above .005 requires two event-disjoint sets each rejecting all constant-index explanations at .8 degree tolerance'))
    return checks+challenge_checks(lab,answer)

def challenge_checks(lab,answer):
    return [verify_prediction(lab,events(lab),lambda basis,new,c:
        {e['conditions']['wavelength_nm'] for e in new}==set(WAVELENGTHS_NM)
        and all(e['conditions']['incident_angle_deg']>=15 and e['value']>=5 for e in new)
        and all(all(separated(e['conditions'],b['conditions']) for b in basis
                    if b['conditions']['wavelength_nm']==e['conditions']['wavelength_nm']) for e in new))]
