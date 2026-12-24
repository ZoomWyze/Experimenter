"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
from phybench.core import outcomes

def scientific_problem(a):
    if not isinstance(a, dict):
        return 'a scientific declaration is required'
    p = outcomes.require_numbers(a, ('a_nm', 'c_nm', 'zero_deg'))
    if p:
        return p
    if a.get('centering') not in ('P', 'I') or a.get('symmetry') not in ('cubic', 'tetragonal'):
        return 'invalid lattice family'
    if not 0.35 <= a['a_nm'] <= 0.46 or not 0.95 <= a['c_nm'] / a['a_nm'] <= 1.12 or (not -0.5 <= a['zero_deg'] <= 0.5):
        return 'lattice outside public inference domain'
    if a['symmetry'] == 'cubic' and a['a_nm'] != a['c_nm']:
        return 'cubic requires c=a'
    return None

def submission_problem(lab, a):
    p = scientific_problem(a)
    if p:
        return p
    if not isinstance(a, dict):
        return 'no answer submitted'
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    p = submission_problem(lab, answer)
    science = []
    evidence = []
    errors = {}
    diag = {}
    if not p:
        t = lab.truth()
        a = answer
        errors = {k: abs(a[k] / t[k] - 1) for k in ('a_nm', 'c_nm')}
        errors['zero_deg'] = abs(a['zero_deg'] - t['zero_deg'])
        science = [outcomes.check('centering', a['centering'] == t['centering']), outcomes.check('symmetry', a['symmetry'] == t['symmetry'])] + [outcomes.check(k + '_accuracy', v <= (0.02 if k == 'zero_deg' else 0.005) + 1e-10) for k, v in errors.items()]
    r = result_only.result(lab, answer, checks=science, errors=errors, diagnostics=diag, problem=p, verification_domain='finite kinematic powder metric and received prospective centroid spectra')
    from phybench.core.evaluator_freeze import normalize
    return normalize(r)
EVALUATOR_VERSION = 'powder_lattice_identification-result-only-v5.1-required-review-v1'


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'inverse_d2_nm2': (0, 0.001), 'allowed': (0, 0), 'zero_deg': (0.01, 0)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for h in range(0, 3):
        for k in range(0, 3):
            for l in range(0, 3):
                if h or k or l:
                    yield dict(h=h, k=k, l=l)

def response_truth(lab, q):
    m = lab._model
    (h, k, l) = (q['h'], q['k'], q['l'])
    return dict(inverse_d2_nm2=(h * h + k * k) / m.a ** 2 + l * l / m.c ** 2, allowed=int(m.centering == 'P' or (h + k + l) % 2 == 0), zero_deg=m.offset)

REFERENCE_ADDITIONAL = False
