"""Accept one actual dissolved recovered product, irrespective of its route."""
import numpy as np
from phybench.core import result_only
from phybench.core.outcomes import check
from .model import saturation
TOLERANCES=dict(protein_abs=.00005,activity_zero=.00005,activity_endpoint=.00005,product_volume=.0005,product_saturation=.00005)
EVALUATOR_VERSION = 'enzyme_fractionation_prep-result-only-v5.4-public-contract-v2'
def evaluate_episode(lab,answer):
    if not isinstance(answer,dict):return result_only.result(lab,answer,problem='submit the actual product')
    b=lab.batches.get(lab.product)
    accessible=b is not None and not (lab.dialysis and lab.dialysis['batch']==lab.product)
    q={}
    if b is not None:
        q=dict(purity=float(b.protein[0]/max(sum(b.protein),1e-12)),recovery=float(b.protein[0]/lab._model.initial[0]),saturation=saturation(b.volume,b.salt,b.temperature),volume_ml=b.volume,
               native_specific_activity_u_mg=100*lab._model.activity_fraction(b),
               active_recovery=float(b.protein[0]/lab._model.initial[0])*lab._model.activity_fraction(b))
    return result_only.result(lab,answer,checks=[
        check('accessible_product',accessible,'one designated recovered product'),
        check('product_purity',bool(q and q['purity']>=.85-1e-12),'actual E mass purity >=0.85'),
        check('native_specific_activity',bool(q and q['native_specific_activity_u_mg']>=80.-1e-12),'actual native-matrix activity >=80 U per mg E'),
        check('original_activity_recovery',bool(q and q['active_recovery']>=.60-1e-12),'retained native catalytic units / original salt-free feed units >=0.60'),
        check('residual_salt',bool(q and q['saturation']<=.05+1e-12),'actual saturation <=0.05'),
        check('remaining_volume',bool(q and q['volume_ml']>=2.-1e-12),'remaining volume >=2 mL'),
        check('dissolved_product',bool(b is not None and np.allclose(lab._model.dissolved(b),b.protein,rtol=0,atol=1e-8)),'entire product dissolved; numerical tolerance 1e-8 mg')],details={'quality':q})
