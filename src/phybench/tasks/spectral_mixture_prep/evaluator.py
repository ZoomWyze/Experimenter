"""Accept the actual current homogeneous mixture; never assess acquisition paths."""
import numpy as np
from phybench.core import result_only
from phybench.core.outcomes import check

EVALUATOR_VERSION = 'spectral_mixture_prep-result-only-v7.3-public-contract-v2'


def evaluate_episode(lab, answer, verification_seed=None):
    if not isinstance(answer, dict):
        return result_only.result(lab, answer, problem='a current batch submission is required')
    revision = answer.get('batch_revision')
    if isinstance(revision, bool) or not isinstance(revision, int) or revision != lab.revision:
        return result_only.result(lab, answer, problem='submit the current integer batch revision')
    truth = lab.truth()
    target = np.array(truth['target_mm'])
    actual = np.array(truth['product_mm'])
    error = np.abs(actual-target)/target
    mixed = lab.mixed_batch_record
    checks = [check('component_a', np.isfinite(error[0]) and error[0] <= .04 + 1e-12, 'actual A within 4%'),
              check('component_b', np.isfinite(error[1]) and error[1] <= .04 + 1e-12, 'actual B within 4%'),
              check('homogeneous_batch', lab.batch_mixed and mixed is not None
                    and mixed['revision'] == lab.revision and abs(mixed['value']-100.) <= .05 + 1e-12,
                    'current homogeneous 100 mL prepared batch'),
              check('retained_volume', 50. <= lab.batch_volume <= 100., 'at least 50 mL retained')]
    return result_only.result(lab, answer, checks=checks,
        errors={'component_a_relative': float(error[0]), 'component_b_relative': float(error[1])},
        diagnostics={'samples_used': len(lab.samples), 'retained_ml': lab.batch_volume,
                     'observation_disturbance_exposed': lab._model.anomaly_id is not None})


# Historical entry-point names dispatch directly to this version's verifier.
verify_scientific_outcome = evaluate_episode
verify_outcome = evaluate_episode
