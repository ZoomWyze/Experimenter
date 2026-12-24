"""Actual retained phase mass and required reliability judgment."""
from phybench.core import result_only
from phybench.core.outcomes import check
from phybench.core.response_expression import Program
import numpy as np
import math
EVALUATOR_VERSION='solid-state-spinel-result-only-1.8'
INPUTS=('temperature1_c','hours1','temperature2_c','hours2')
OUTPUTS=('spinel_fraction',)

def verification_conditions(lab):
    rng=np.random.default_rng(np.random.SeedSequence([lab.seed,74317]))
    values=rng.uniform(0,1,(47,4))*[250,3.75,250,3.75]+[1150,.25,1150,.25]
    return np.vstack((values,[[1150,4,1400,4],[1400,4,1150,4],[1250,.5,1325,2],[1325,2,1250,.5]]))
def submission_problem(lab,answer):
    if not isinstance(answer,dict) or type(answer.get('batch_id')) is not int or answer['batch_id'] not in lab.batches:
        return 'Submit the integer batch_id of the retained product.'
    try:
        program=Program(answer.get('response_model'),INPUTS)
        for row in verification_conditions(lab):
            result=program.run(dict(zip(INPUTS,map(float,row))))
            if set(result)!=set(OUTPUTS) or any(np.shape(result[key])!=() or not np.isreal(result[key]) or not math.isfinite(float(result[key])) for key in OUTPUTS):
                return 'response_model must return one finite real spinel_fraction throughout the declared domain.'
    except (ValueError,TypeError,ArithmeticError):return 'response_model must be computable using the declared manufacturing inputs.'
    return None
def evaluate_episode(lab,answer):
    problem=submission_problem(lab,answer)
    checks=[]
    if not problem:
        b=lab.batches[answer['batch_id']]
        mass=sum(b[key] for key in ('mgo','alumina','spinel','volatiles'))
        checks=[check('retained_mass',mass>=1.),check('spinel_phase_fraction',mass>0 and b['spinel']/mass>=.97),check('specific_surface_area',lab._model.surface_area(b)>=2.)]
        program=Program(answer['response_model'],INPUTS)
        errors={key:[] for key in OUTPUTS}
        for row in verification_conditions(lab):
            got=program.run(dict(zip(INPUTS,map(float,row))));expected=lab._model.manufacturing_response(*map(float,row))
            for key in OUTPUTS:errors[key].append(abs(float(got[key])-expected[key]))
        # Private prediction precision is separate from actual product goals.
        # It permits propagated assay/peak quantization over the public
        # thermal domain; no strategy name or sample-count requirement is used.
        checks += [check('manufacturing_phase_response',max(errors['spinel_fraction'])<=.01)]
    return result_only.result(lab,answer,checks=checks,problem=problem,verification_domain='actual retained product and independent in-domain two-segment manufacturing conditions')
