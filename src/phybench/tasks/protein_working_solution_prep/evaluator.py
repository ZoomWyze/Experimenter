"""Grade the actual homogeneous product without evidence prerequisites."""
from phybench.core import result_only
from phybench.core.outcomes import check

EVALUATOR_VERSION = 'protein_working_solution_prep-result-only-v5.3-public-contract-v2'


def evaluate_episode(lab, answer):
    if not isinstance(answer, dict):
        return result_only.result(lab, answer, problem='a product submission is required')
    truth = lab.truth()
    error = abs(truth['concentration_mg_ml'] / lab.public_setup()['target_concentration_mg_ml'] - 1)
    checks = [
        check('concentration', error <= .03 + 1e-12, 'actual BSA concentration within 3% of the public target in mg/mL'),
        check('prepared_volume', abs(lab.final_mix_volume - 10.) <= .05 + 1e-12,
              'homogeneous prepared volume 10.00 mL within 0.05 mL'),
        check('retained_volume', 8.5 <= lab.volume <= 10.05 + 1e-12, 'at least 8.5 mL retained'),
        check('homogeneous_product', lab.mixed, 'current product is homogeneous'),
    ]
    return result_only.result(lab, answer, checks=checks,
        errors={'concentration_relative': error},
        details={'product_quality': {'concentration_mg_ml': truth['concentration_mg_ml'],
                 'relative_error': error, 'volume_ml': lab.final_mix_volume, 'retained_ml': lab.volume}})
