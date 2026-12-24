"""Final composition, retained amount, original-feed recovery and stopped heat."""
from phybench.core import result_only
from phybench.core.outcomes import check
EVALUATOR_VERSION = 'batch_distillation_prep-result-only-v5.3-public-contract-v2'

def evaluate_episode(lab, answer):
    if not isinstance(answer, dict):
        return result_only.result(lab, answer, problem='a finished product submission is required')
    truth, setup = lab.truth(), lab.public_setup()
    error = abs(truth['product_x']-setup['target_component_a_fraction'])
    checks = [
        check('composition', error <= setup['composition_tolerance']+1e-12, 'actual A mole fraction within 0.012 of the public target'),
        check('homogeneous_product', lab.product_mixed, 'current product is homogeneous'),
        check('retained_amount', truth['product_volume_ml'] >= setup['minimum_product_volume_ml']-1e-12, 'at least 20 mL retained'),
        check('original_feed_recovery', truth['a_recovery'] >= setup['minimum_a_recovery']-1e-12, 'at least 25% of original A retained'),
        check('heating_stopped', lab.power == 0., 'heating stopped in final apparatus state'),
    ]
    return result_only.result(lab, answer, checks=checks, errors={'composition_absolute': error},
        diagnostics={'samples_used': len(lab.samples), 'observation_disturbance_exposed': lab._model.anomaly_id is not None})
