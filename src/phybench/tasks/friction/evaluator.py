"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific outcome and acquired-evidence decisions; no weighted path."""
import math
from phybench.core import outcomes
from .contract import READING_TOLERANCES
EVALUATOR_VERSION = 'friction-result-only-v4.3-public-contract-v2'
LIMITS = dict(mu_s=0.125, mu_k=0.125, mu_0=0.15, velocity_coefficient_s_per_m=0.25)
UNITS = dict(angle='deg', static='boolean', motion='m', time='s')

def _number(value):
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False

def submission_problem(lab, a):
    if not isinstance(a, dict):
        return 'no answer submitted'
    if a.get('model_family') not in ('coulomb', 'velocity_dependent', 'inconclusive'):
        return 'unknown model_family'
    keys = ['theta_c_deg', 'mu_s'] + (['mu_k'] if a['model_family'] == 'coulomb' else ['mu_0', 'velocity_coefficient_s_per_m'] if a['model_family'] == 'velocity_dependent' else [])
    problem = outcomes.require_numbers(a, keys)
    if problem:
        return problem
    for key in ('theta_c_deg', *LIMITS):
        if a.get(key) is not None and (not _number(a[key]) or a[key] < 0):
            return key + ' must be null or a finite nonnegative JSON number'
    if not 0 <= a['theta_c_deg'] <= 45:
        return 'theta_c_deg is outside 0..45 deg'
    if any(type(a.get(k)) is not bool for k in ('mu_k_less_mu_s','mass_invariant')):
        return 'mu_k_less_mu_s and mass_invariant must be scientific booleans'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate
    if is_model(answer):
        return evaluate(lab, answer)
    problem = submission_problem(lab, answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    truth = lab.truth()
    checks = [outcomes.check('model_family_correct', answer['model_family'] == truth['model_family'])]
    theta_from_static = math.degrees(math.atan(answer['mu_s']))
    theta_consistent = abs(answer['theta_c_deg'] - theta_from_static)
    checks.append(outcomes.check('critical_angle_consistent_with_static_friction',
                                 theta_consistent <= 0.25 + 1e-12))
    errors = {}
    errors['critical_angle_consistency_deg'] = theta_consistent
    fields = ['mu_s'] + (['mu_0', 'velocity_coefficient_s_per_m'] if truth['model_family'] == 'velocity_dependent' else ['mu_k'])
    for key in fields:
        value = answer.get(key)
        true_value = truth[key]
        error = abs(value - true_value) / true_value if _number(value) and true_value else 0.0 if value == 0.0 else None
        errors[key] = error
        checks.append(outcomes.check(key + '_correct', error is not None and error <= LIMITS[key] + 1e-12))
    checks.extend([outcomes.check('kinetic_less_static', answer['mu_k_less_mu_s'] is True), outcomes.check('mass_invariant', answer['mass_invariant'] is True)])
    result = result_only.result(lab, answer, checks=checks, errors=errors)
    return result


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'position_m': (0.001, 0.02), 'acceleration_m_s2': (0.03, 0.02), 'critical_angle_deg': (1.6, 0)}

def response_queries(seed, **options):
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 3912243]))
    temperature_c = options.get('temperature_c')
    for mass in (50, 100, 200, 400):
        for angle in (35.0, 40.0, 45.0):
            for time in (0.0, 0.2, 0.5):
                yield dict(mass_g=mass, angle_deg=angle, time_s=time)
    for _ in range(12):
        yield dict(mass_g=int(rng.choice([50, 100, 200, 400])), angle_deg=float(rng.uniform(35, 45)), time_s=float(rng.uniform(0, 0.5)))

def response_truth(lab, q):
    from phybench.tasks.friction.validation import trajectory
    t = lab.truth()
    mu = t['mu_k'] if t['mu_0'] is None else t['mu_0']
    c = t['velocity_coefficient_s_per_m'] or 0.0
    (x, v) = trajectory(q['angle_deg'], np.array([q['time_s']]), mu, c)
    angle = math.radians(q['angle_deg'])
    acceleration = 9.81 * (math.sin(angle) - (mu + c * float(v[0])) * math.cos(angle))
    return dict(position_m=float(x[0]), acceleration_m_s2=acceleration, critical_angle_deg=t['theta_c_deg'])

def encode_fitted(answer):
    steps = []

    def step(name, expression):
        steps.append(dict(name=name, expression=expression))
    revised = answer['model_family'] == 'velocity_dependent'
    constants = dict(mu=answer['mu_0'] if revised else answer['mu_k'], c=answer['velocity_coefficient_s_per_m'] if revised else 0.0, theta=answer['theta_c_deg'])
    step('angle', 'angle_deg*pi/180')
    step('drive', '9.81*(sin(angle)-mu*cos(angle))')
    step('rate', '9.81*c*cos(angle)')
    outputs = dict(position_m='drive*time_s*time_s/2 if rate==0 else drive*(time_s+expm1(-rate*time_s)/rate)/rate', acceleration_m_s2='drive*exp(-rate*time_s)', critical_angle_deg='theta')
    return dict(constants=constants, steps=steps, outputs=outputs)

REFERENCE_ADDITIONAL = False
