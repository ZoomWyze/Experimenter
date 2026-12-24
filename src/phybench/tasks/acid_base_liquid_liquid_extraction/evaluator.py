"""Accept only the actual collected product and execution validity."""
from phybench.core import result_only
from phybench.core.outcomes import check
from .contract import RECOVERY_MIN, PURITY_MIN

EVALUATOR_VERSION = 'acid_base_liquid_liquid_extraction-result-only-v5.3-public-contract-v2'

def evaluate_episode(lab, answer):
    if not isinstance(answer, dict):
        return result_only.result(lab, answer, problem='a pooled-product submission is required')
    m, truth = lab._model, lab.truth()
    checks = [
        check('a_recovery', truth['recovery'] >= RECOVERY_MIN-1e-12, 'actual A recovery at least 0.92'),
        check('a_purity', truth['purity'] >= PURITY_MIN-1e-12, 'actual A mass purity at least 0.92'),
        check('solvent_budget', m.solvent_used <= 30.+1e-12, 'fresh organic solvent at most 30 mL'),
        check('collected_product', m.product_volume > 0 and m.active_volume == 0., 'pooled product with no active contact'),
    ]
    return result_only.result(lab, answer, checks=checks,
        errors={'recovery_shortfall': max(0., RECOVERY_MIN-truth['recovery']),
                'purity_shortfall': max(0., PURITY_MIN-truth['purity'])},
        diagnostics={'contacts': len(m.contacts), 'assays': len(lab._displayed),
                     'observation_disturbance_exposed': lab._anomaly_used})
