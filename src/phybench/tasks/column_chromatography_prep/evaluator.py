"""Only the actual retained mixed product determines scientific correctness."""
from phybench.core import result_only
from phybench.core.outcomes import check
from .spec import TASK
VERSION=TASK.metadata['version']
EVALUATOR_VERSION = 'column_chromatography_prep-result-only-v4.4-public-contract-v2'
TOLERANCES={'tlc_position_mm':.5,'solvent_strength':.01,'column_volume_ml':.025,'fraction_a_mg':.005,'fraction_b_mg':.005,'product_mass_mg':.05,'detector_a_fraction':.0005,'detector_b_fraction':.0005}
def evaluate_episode(lab,answer):
    if not isinstance(answer,dict):return result_only.result(lab,answer,problem='submit the actual product')
    t=lab.truth()
    return result_only.result(lab,answer,checks=[
        check('product_purity',t['product_purity']>=.90-1e-12,'actual A mass purity >=0.90'),
        check('original_a_recovery',t['recovery_fraction']>=.30-1e-12,'retained A / original feed A >=0.30'),
        check('mixed_product',bool(lab.product_mixed),'actual homogeneous mixed product')])
