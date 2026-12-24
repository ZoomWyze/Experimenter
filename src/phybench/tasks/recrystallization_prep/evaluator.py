"""Only the actual retained dry product determines scientific correctness."""
from phybench.core import result_only
from phybench.core.outcomes import check
from .spec import TASK
VERSION=TASK.metadata['version']
EVALUATOR_VERSION = 'recrystallization_prep-result-only-v5.3-public-contract-v2'

def evaluate_episode(lab,answer):
    bid=answer.get('batch_id') if isinstance(answer,dict) else None
    if type(bid) is not int or not 0<=bid<len(lab.batches):
        return result_only.result(lab,answer,problem='batch_id must identify an existing product')
    b=lab.batches[bid];mass=b['target']+b['impurity']
    purity=b['target']/mass if mass else 0.
    recovery=b['target']/(2*lab._model.target_fraction)
    solvent=b['residual_solvent_g']/(mass+b['residual_solvent_g']) if mass else 1.
    return result_only.result(lab,answer,checks=[
        check('dry_product',b['phase'] in ('collected','washed','drying','dry') and mass>0,'actual collected crystalline solid'),
        check('purity',purity>=.985-1e-12,'actual target mass fraction >=0.985'),
        check('original_target_recovery',recovery>=.60-1e-12,'retained target / original target >=0.60'),
        check('residual_solvent',solvent<=.002+1e-12,'actual residual preparation solvent mass fraction <=0.002'),
        check('solvent_budget',lab.solvent_used<=18+1e-9,'total preparation solvent <=18 mL')],
        details=dict(product_quality=dict(purity=purity,recovery=recovery,retained_g=mass,
                     solvent_used_ml=lab.solvent_used,residual_solvent_fraction=solvent)))
