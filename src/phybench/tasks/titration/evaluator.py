"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Independent scientific results and received titration evidence."""
import math
from phybench.core.outcomes import check
from phybench.core.evaluator_freeze import normalize
from .model import MODEL_FAMILIES, INDICATORS
VERSION = '2.0'
EVALUATOR_VERSION = 'titration-result-only-v5.1-required-review-v1'
BURETTE_GATE_ML = 0.05
PH_GATE = 0.005
SCORE_WEIGHTS = {}

def finite(x):
    return isinstance(x, (int, float)) and (not isinstance(x, bool)) and result_only.scoring.finite(x)

def submission_problem(a):
    if not isinstance(a, dict):
        return 'no titration result submitted'
    kind = a.get('model_family')
    if kind not in MODEL_FAMILIES:
        return 'provide a supported model_family'
    for key in ('acid_concentration_M', 'second_component_concentration_M'):
        v = a.get(key)
        if key == 'acid_concentration_M' or kind == 'strong_weak_mixture' or v is not None:
            if not finite(v) or not 0.001 <= v <= 0.2:
                return 'concentrations must be finite JSON numbers in 0.001..0.2 M'
    for key, upper in (('pka_values', 12), ('equivalence_volumes_ml', 49)):
        vs = a.get(key)
        if not isinstance(vs, list) or len(vs) > 2 or any((not finite(v) or not (1 <= v <= upper if key == 'pka_values' else 0 <= v <= upper) for v in vs)) or any((x >= y for x, y in zip(vs, vs[1:]))):
            return 'ordered finite pKa and equivalence arrays required'
    if a.get('recommended_indicator') not in INDICATORS:
        return 'provide a listed indicator'
    return None

def displayed_readings(lab):
    return [dict(r) for r in lab._displayed]

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    problem = submission_problem(answer)
    if problem:
        return result_only.result(lab, answer, problem=problem)
    t = lab.truth()
    checks = [check('acid_system_correct', answer['model_family'] == t['model_family']), check('indicator_suitable', answer['recommended_indicator'] in t['acceptable_indicators'])]
    errors = {}
    for key, tol in (('acid_concentration_M', 0.02), ('second_component_concentration_M', 0.04)):
        target = t.get(key)
        if target is not None:
            value = answer.get(key)
            err = abs(value - target) / target if finite(value) else None
            errors[key] = err
            checks.append(check('accuracy_' + key, err is not None and err <= tol + 1e-10))
    for key, limits in (('pka_values', [0.3, 0.15] if t['model_family'] == 'diprotic' else [0.15]), ('equivalence_volumes_ml', [0.25, 0.25])):
        values = answer[key]
        targets = t[key]
        checks.append(check(key + '_count', len(values) == len(targets)))
        for i, target in enumerate(targets):
            err = abs(values[i] - target) if i < len(values) else None
            errors[key + str(i)] = err
            checks.append(check('accuracy_' + key + str(i), err is not None and err <= limits[i] + 1e-10))
    scientific = result_only.result(lab, answer, checks=checks, errors=errors)
    r = scientific

    return normalize(r)


# Private response-model verification hooks.
response_limits = {'ph': (0.03, 0)}

def response_queries(seed, **options):
    import numpy as np
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    for ml in np.arange(0, 48.0001, 0.25):
        yield dict(delivered_ml=float(round(ml, 2)))
    for _ in range(48):
        yield dict(delivered_ml=float(r.integers(961) * 0.05))

def response_truth(lab, q):
    import math
    import numpy as np
    m = lab._model
    return dict(ph=m.ph(q['delivered_ml']))

def response_adjust_tolerance(lab, q, truth, tolerance):
    import numpy as np
    v = q['delivered_ml']
    floor = max(abs(lab._model.ph(max(0, v-.01))-float(truth)),
                abs(lab._model.ph(v+.01)-float(truth)))
    return np.maximum(tolerance, floor)

FREEZE_LOCAL_INPUT_PROPAGATION = 'titration additionally propagates +/-0.01 mL meniscus uncertainty into local pH floor'
