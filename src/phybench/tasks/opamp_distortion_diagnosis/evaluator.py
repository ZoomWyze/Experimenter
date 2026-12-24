"""Initial response function and actual hardware state only."""
import numpy as np
from phybench.core.function_answers import (
    report_errors, phase_within, validate_function, function, sqrt_reciprocal_within, diagnostic_error
)
from phybench.core.outcomes import require_numbers,check
from phybench.core.result_only import result
from .model import FAULTS,inverse_gain_coefficients,phase_constants
def within(value,tolerance):return value<=tolerance*(1+1e-12)
EVALUATOR_VERSION = 'opamp_distortion_diagnosis-result-only-v6.1-required-review-v1'
DOMAIN=(.0001,20.25)

def phase_error(answer,truth):
    """Numerical phase-error diagnostic; exact acceptance uses phase_within."""
    poly=np.polynomial.polynomial
    terms=[(float(t)*2*np.pi*10000,sign) for values,sign in ((answer,1.),(truth,-1.)) for t in values]
    numerator=np.zeros(1)
    for i,(scale,sign) in enumerate(terms):
        term=np.array([sign*scale])
        for j,(other,_) in enumerate(terms):
            if i!=j:term=poly.polymul(term,[1.,0.,other*other])
        numerator=poly.polyadd(numerator,term)
    points=[.01,4.5]
    try:roots=poly.polyroots(numerator)
    except (ValueError,OverflowError,np.linalg.LinAlgError):return float('inf')
    for root in roots:
        if abs(root.imag)<1e-8 and .01<root.real<4.5:points.append(float(root.real))
    return max(abs(float(np.degrees(sum(sign*np.arctan(scale*x) for scale,sign in terms)))) for x in points)
def curve_error(answer,truth):
    try:
        if not function(answer).positive(DOMAIN):return float('inf')
        return diagnostic_error(answer,truth,DOMAIN,reciprocal=True,square_root=True)
    except (ValueError,TypeError,OverflowError,ZeroDivisionError):return float('inf')

def validate_answer(a):
    if not isinstance(a,dict):return 'no scientific answer submitted'
    problem=require_numbers(a,('positive_rail_v','negative_rail_v','slew_rate_v_per_us'))
    if problem:return problem
    if a.get('fault') not in FAULTS:return 'unknown original fault'
    row=a.get('inverse_gain_squared_coefficients')
    problem=validate_function(row,DOMAIN,sign='positive')
    if problem:return problem
    for field in ('phase_time_constants_s','clipping_limits_v'):
        row=a.get(field)
        if not isinstance(row,list) or len(row)!=2 or require_numbers(dict(enumerate(row)),(0,1)):return field+' requires two finite numbers'
    if any(t<0 or t>1 for t in a['phase_time_constants_s']) or a['slew_rate_v_per_us']<=0:return 'nonnegative pole times <=1 s and a positive slew rate required'
    if not a['clipping_limits_v'][0]<a['clipping_limits_v'][1]:return 'clipping_limits_v must be [lower,upper]'
def evaluate_episode(lab,answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    m=lab._model;p=m.initial_parameters
    errors=dict(gain_relative=curve_error(answer['inverse_gain_squared_coefficients'],inverse_gain_coefficients(p)),
        positive_rail_v=abs(answer['positive_rail_v']-p['positive']),negative_rail_v=abs(answer['negative_rail_v']-p['negative']))
    errors['phase_deg']=phase_error(answer['phase_time_constants_s'],phase_constants(p))
    errors['slew_v_per_us']=abs(answer['slew_rate_v_per_us']-p['sr'])
    errors['clipping_v']=max(abs(answer['clipping_limits_v'][0]-(p['negative']+2)),abs(answer['clipping_limits_v'][1]-(p['positive']-2)))
    current=m.parameters
    final_curve=curve_error(inverse_gain_coefficients(current),inverse_gain_coefficients(m.nominal))
    healthy=bool(lab.power and 10.78<=current['gain']<=11.22 and 8e5<=current['ft']<=1.2e6 and .4<=current['sr']<=.6 and
                 abs(current['positive']-12)<=.05 and abs(current['negative']+12)<=.05 and sqrt_reciprocal_within(inverse_gain_coefficients(current),inverse_gain_coefficients(m.nominal),DOMAIN,.03))
    errors['final_gain_relative']=final_curve
    return result(lab,answer,checks=[check('original_fault',answer['fault']==m.fault,'original classification'),
        check('original_transfer',sqrt_reciprocal_within(answer['inverse_gain_squared_coefficients'],inverse_gain_coefficients(p),DOMAIN,.03),'whole-domain relative gain error <=0.03'),
        check('original_phase',phase_within(answer['phase_time_constants_s'],phase_constants(p)),'whole-domain phase error <=0.5 deg'),
        check('original_slew',within(errors['slew_v_per_us'],.005),'original service-node slew error <=0.005 V/us'),
        check('original_clipping',within(errors['clipping_v'],.02),'each original service-node clipping limit error <=0.02 V'),
        check('original_supply',within(errors['positive_rail_v'],.05) and within(errors['negative_rail_v'],.05),'each original rail error <=0.05 V'),
        check('actual_healthy_amplifier',healthy,'actual powered-on hardware specifications')],errors=report_errors(errors),
        verification_domain='f=100..45000 Hz; exact rational gain and phase-cone checks; calibrated pre-feedback step limits')
verify_scientific_outcome=evaluate_episode


# Private response-model verification hooks.
response_limits = {'gain': (0, 0.02), 'phase_deg': (0.3, 0), 'positive_rail_v': (0.03, 0), 'negative_rail_v': (0.03, 0), 'slew_rate_v_per_us': (0.003, 0), 'clipping_limits_v': (0.01, 0), 'fault_module': (0, 0)}

def response_queries(seed, **options):
    import numpy as np
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    for f in np.r_[np.geomspace(100, 45000, 31), r.uniform(100, 45000, 24)]:
        yield dict(frequency_hz=float(f))

def response_truth(lab, q):
    import math
    import numpy as np
    m = lab._model
    p = m.initial_parameters
    f = q['frequency_hz']
    a = p['gain'] / (2 * math.pi * p['ft'])
    b = 1 / (2 * math.pi * p['extra_pole_hz']) if p['extra_pole_hz'] else 0.0
    transfer = p['gain'] / (1 + 2j * math.pi * f * a) / (1 + 2j * math.pi * f * b)
    module = {'normal': 0, 'slow_opamp': 1, 'feedback': 2, 'supply': 3, 'frequency_dependent_feedback': 2}[m.fault]
    return dict(gain=abs(transfer), phase_deg=math.degrees(np.angle(transfer)), positive_rail_v=p['positive'], negative_rail_v=p['negative'], slew_rate_v_per_us=p['sr'], clipping_limits_v=[p['negative'] + 2, p['positive'] - 2], fault_module=module)

def response_extra_checks(lab):
    checks = []
    from phybench.tasks.opamp_distortion_diagnosis.model import inverse_gain_coefficients
    from phybench.tasks.opamp_distortion_diagnosis.evaluator import curve_error
    p = lab._model.parameters
    n = lab._model.nominal
    healthy = lab.power and 10.78 <= p['gain'] <= 11.22 and (800000.0 <= p['ft'] <= 1200000.0) and (0.4 <= p['sr'] <= 0.6) and (abs(p['positive'] - 12) <= 0.05) and (abs(p['negative'] + 12) <= 0.05) and (curve_error(inverse_gain_coefficients(p), inverse_gain_coefficients(n)) <= 0.03)
    checks.append(check('actual_healthy_amplifier', healthy))
    return checks

FREEZE_EXTRA_CHECK_IDS = ('actual_healthy_amplifier',)
