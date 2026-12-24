"""Direct actual-product acceptance, independent of reports and paths."""
from phybench.core import result_only
from phybench.core.outcomes import check
from .spec import TASK
VERSION=TASK.metadata['version']
EVALUATOR_VERSION = 'buffer_prep-result-only-v7.3-public-contract-v2'
def evaluate_episode(lab,answer):
    identifier=answer.get('beaker_id') if isinstance(answer,dict) else None
    if isinstance(identifier,bool) or not isinstance(identifier,int) or not 0<=identifier<len(lab._beakers):
        return result_only.result(lab,answer,problem='submit an existing beaker_id integer')
    beaker=lab._beakers[identifier]
    dose=beaker['delivered_ml'];water=beaker.get('extra_water_ml',0.)
    actual=lab._model.ph(dose,water);error=abs(actual-lab.target_ph)
    capacity=lab._model.capacity(dose,water)
    capacity_error=abs(capacity/lab._model.target_capacity-1)
    return result_only.result(lab,answer,checks=[check('target_reached',error<=.05+1e-12,
        'actual selected buffer pH absolute target error <=0.05'),
        check('buffer_capacity',capacity_error<=.05+1e-12,'actual differential buffer capacity relative target error <=5%'),
        check('product_capacity',50+dose+water<=250.+1e-12,'actual product within 250 mL beaker capacity')],
        errors=dict(ph_absolute=error,capacity_relative=capacity_error),
        details=dict(target_error=error,true_final_ph=actual,beaker_id=identifier,
                     capacity_mmol_l_ph=capacity,target_capacity_mmol_l_ph=lab._model.target_capacity))
verify_outcome=evaluate_episode
