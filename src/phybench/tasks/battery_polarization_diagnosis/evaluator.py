"""Original load response, subsystem identity, actual post-replacement test."""
import math
from itertools import product
import numpy as np
from phybench.core import result_only
from phybench.core.outcomes import check
from phybench.core.response_expression import Program
EVALUATOR_VERSION='battery-polarization-result-only-1.8'
INPUTS=('current_a','time_s','conditioning_a','conditioning_s','rest_s')
def submission_problem(lab,answer):
    if not isinstance(answer,dict) or answer.get('fault') not in ('connector','cell'):
        return 'Submit fault connector or cell and an initial response_model.'
    try:
        program=Program(answer.get('response_model'),INPUTS)
        for row in verification_conditions(lab):
            result=program.run(dict(zip(INPUTS,map(float,row))))
            if set(result)!={'voltage_v'} or np.shape(result['voltage_v'])!=() or not np.isreal(result['voltage_v']) or not math.isfinite(float(result['voltage_v'])):
                return 'Return one finite real voltage_v throughout the apparatus domain.'
    except (ValueError,TypeError,ArithmeticError):return 'response_model must be computable using the declared inputs.'
    return None
def evaluate_episode(lab,answer):
    problem=submission_problem(lab,answer)
    checks=[]
    if not problem:
        model=Program(answer['response_model'],INPUTS)
        errors=[]
        try:
            for row in verification_conditions(lab):
                got=model.run(dict(zip(INPUTS,map(float,row))))['voltage_v']
                if np.shape(got)!=() or not np.isreal(got):raise ValueError('real scalar required')
                errors.append(abs(float(got)-float(lab._model.voltage(row[0],row[1],conditioning_a=row[2],conditioning_s=row[3],rest_s=row[4],original=True))))
            checks.append(check('initial_voltage_response',max(errors)<=.006))
        except (ValueError,TypeError,ArithmeticError):problem='response_model is not finite real over the apparatus domain.'
        checks.extend([check('original_fault',answer['fault']==lab._model.fault),
                       check('responsible_module_replaced',lab._model.replacement==lab._model.fault),
                       check('actual_load_drop',lab._model.ocv-float(lab._model.voltage(1.,60.))<=.25)])
    return result_only.result(lab,answer,checks=checks,problem=problem,
                             verification_domain='original assembly response on independent in-domain rested and conditioning/rest/test sequences and actual replacement load test')

def verification_conditions(lab):
    r=np.random.default_rng(np.random.SeedSequence([lab.seed,9713]))
    times=np.r_[0.,.01,.1,1.,10.,60.,np.exp(r.uniform(np.log(.01),np.log(60),61))]
    currents=r.uniform(.2,1.5,len(times))
    base=np.vstack((np.column_stack((currents,times)),[[.2,0],[.2,60],[1.5,0],[1.5,60]]))
    history=np.column_stack((r.uniform(.2,1.5,len(times)),times,r.uniform(.2,1.5,len(times)),np.exp(r.uniform(np.log(.01),np.log(60),len(times))),np.exp(r.uniform(np.log(.001),np.log(60),len(times)))))
    corners=np.array([[.2,0,1.5,60,0],[1.5,.03,1.,30,0],[.2,1,1.5,60,.1],[1.,10,.2,0,0],[1.,.1,0,60,0],[1.5,60,1.5,60,60]])
    # Short test transients can coincide with residual polarization after a
    # long conditioning load and an intermediate rest. Independent random
    # coordinates sparsely cover that interaction. Cross the two load limits
    # with the acquisition time scales and conditioning/rest regimes, retaining
    # random interior conditions as well. All are reproducible apparatus inputs;
    # this stencil and the unchanged precision remain developer-private.
    sequences=np.array(list(product(
        (.2,1.5), (0.,.03,.1,.3,1.,3.,10.,30.,60.),
        (.2,1.5), (.03,.3,3.,30.,60.), (0.,.03,.3,3.,10.,30.,60.))))
    return np.unique(np.vstack((np.column_stack((base,np.zeros((len(base),3)))),history,corners,sequences)),axis=0)
