"""Original reactor coefficients and actual final modules only."""
import numpy as np
from phybench.core.function_answers import (
    report_errors, validate_function, reciprocal_within
)
from phybench.core.outcomes import require_numbers,check
from phybench.core.result_only import result
def within(v,t):return v<=t*(1+1e-12)
from phybench.core.finite_domain import reciprocal_relative_error as rational_error

from .model import FAULTS
EVALUATOR_VERSION = 'reactor_mixing_diagnosis-result-only-v5.4-public-contract-v2'
DOMAIN=(0.,2.)
def validate_answer(a):
    if not isinstance(a,dict):return 'no scientific answer submitted'
    error=require_numbers(a,('reaction_rate','mixing_l_min'))
    if error:return error
    if a['reaction_rate']<=0 or a['mixing_l_min']<=0:return 'reaction and mixing coefficients must be positive'
    if a.get('fault') not in FAULTS:return 'unknown original fault'
    row=a.get('pocket_resistance_coefficients')
    return validate_function(row,DOMAIN,sign='positive')

def healthy_modules(lab):
    k,mix,h,alpha=lab._model.current
    return bool(.8<=k<=1.2 and .4<=mix<=.6 and .16<=h<=.24 and
                reciprocal_within([1/h,alpha/h],[1/h,0.],DOMAIN,.08))

def evaluate_episode(lab,answer):
    from phybench.core.discovery_result import is_model, evaluate
    if is_model(answer):
        return evaluate(lab,answer)
    problem=validate_answer(answer)
    if problem:return result(lab,answer,problem=problem)
    m=lab._model;t=m.truth();k,mix,h,alpha=m.current
    errors=dict(reaction_relative=abs(answer['reaction_rate']/t['reaction_rate']-1),mixing_relative=abs(answer['mixing_l_min']/t['mixing_l_min']-1),
        pocket_relative=rational_error(answer['pocket_resistance_coefficients'],t['pocket_resistance_coefficients'],DOMAIN),
        final_pocket_relative=rational_error([1/h,alpha/h],[1/h,0.],DOMAIN))
    healthy=healthy_modules(lab)
    return result(lab,answer,checks=[check('original_fault',answer['fault']==t['fault'],'original classification'),
        check('original_reaction',within(errors['reaction_relative'],.08),'relative error<=8%'),
        check('original_mixing',within(errors['mixing_relative'],.10),'relative error<=10%'),
        check('original_pocket_relation',reciprocal_within(answer['pocket_resistance_coefficients'],t['pocket_resistance_coefficients'],DOMAIN,.08),'whole-domain pocket flow error<=8%'),
        check('actual_healthy_modules',healthy,'actual final coefficients')],errors=report_errors(errors),verification_domain='summed dissolved concentration s=0..2 mol/L; exact rational sign checks')
verify_scientific_outcome=evaluate_episode


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'unreacted_mol_l': (0.0003, 0.002), 'tracer_mol_l': (0.0003, 0.002), 'reaction_rate': (0, 0.08), 'mixing_l_min': (0, 0.1), 'fault_module': (0, 0)}

def response_queries(seed, **options):
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 3912243]))
    temperature_c = options.get('temperature_c')
    for pulse in (0.05, 0.3):
        for feed in (0.0, 1.0):
            for time in (0.0, 4.0, 12.0):
                yield dict(flow_l_min=0.4, feed_mol_l=feed, mixer_factor=1.0, tracer_mol_l=pulse, time_min=time)
    for _ in range(12):
        yield dict(flow_l_min=float(rng.uniform(0.2, 0.8)), feed_mol_l=float(rng.uniform(0, 1)), mixer_factor=float(rng.uniform(0.5, 2)), tracer_mol_l=float(rng.uniform(0.05, 0.3)), time_min=float(rng.integers(1, 601) * 0.02))

def response_truth(lab, q):
    from phybench.tasks.reactor_mixing_diagnosis.model import advance
    m = lab._model
    state = np.zeros((3, 4))
    state[:2, 3] = q['tracer_mol_l']
    y = advance(m.initial, state, flow=q['flow_l_min'], feed=q['feed_mol_l'], speed=q['mixer_factor'], duration=q['time_min'])[2][-1]
    fault = {'none': 0, 'reagent': 1, 'mixer': 2, 'circulation': 3, 'concentration_dependent_circulation': 3}[m.fault]
    return dict(unreacted_mol_l=float(y[0]), tracer_mol_l=float(y[3]), reaction_rate=float(m.initial[0]), mixing_l_min=float(m.initial[1]), fault_module=fault)

def encode_fitted(answer):
    steps = []

    def step(name, expression):
        steps.append(dict(name=name, expression=expression))
    coefficients = answer['pocket_resistance_coefficients']
    if not isinstance(coefficients, list):
        raise ValueError('The developer reactor fit must supply its fitted coefficient list.')
    inverse = coefficients[0]
    alpha = (coefficients[1] if len(coefficients) > 1 else 0.0) / inverse
    constants = dict(k=answer['reaction_rate'], m=answer['mixing_l_min'], h=1 / inverse, alpha=alpha, module={'none': 0, 'reagent': 1, 'mixer': 2, 'circulation': 3, 'concentration_dependent_circulation': 3}[answer['fault']], volumes=[[0.4], [0.4], [0.2]])
    step('exchange', 'lambda z: m*mixer_factor*(z[1]-z[0])')
    step('pocket', 'lambda z: h/(1+alpha*sum(z[1:]))*(z[2]-z[1])')
    step('react', 'lambda z: k*max(z[:,0],0)*max(z[:,1],0)')
    step('rhs', 'lambda t,z: stack([flow_l_min/2*([2*feed_mol_l,0,0,0]-z[0])+exchange(z),flow_l_min/2*([0,2*feed_mol_l,0,0]-z[1])-exchange(z)+pocket(z),-pocket(z)])/volumes + transpose(stack([-react(z),-react(z),react(z),[0,0,0]]))')
    step('state', 'integrate(rhs,[[0,0,0,tracer_mol_l],[0,0,0,tracer_mol_l],[0,0,0,0]],time_min,max(1,ceil(time_min/.05)))')
    outputs = dict(unreacted_mol_l='(state[0,0]+state[1,0])/2', tracer_mol_l='(state[0,3]+state[1,3])/2', reaction_rate='k', mixing_l_min='m', fault_module='module')
    return dict(constants=constants, steps=steps, outputs=outputs)

REFERENCE_ADDITIONAL = False

def response_extra_checks(lab):
    from phybench.core.outcomes import check
    from .evaluator import healthy_modules
    return [check("actual_healthy_modules", healthy_modules(lab))]

FREEZE_EXTRA_CHECK_IDS = ('actual_healthy_modules',)
