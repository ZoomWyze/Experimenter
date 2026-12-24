"""Final scientific results only; optional reports are not assessed."""
from phybench.core import result_only
"""Permutation-invariant science, independent from received observational support."""
import math
from phybench.core import outcomes

def finite_list(v, n):
    return isinstance(v, list) and len(v) == n and all((not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x) for x in v))

def scientific_problem(a):
    if not isinstance(a, dict):
        return 'no scientific answer'
    cs = a.get('components')
    if not isinstance(cs, list) or len(cs) != 3:
        return 'three components required'
    omitted = []
    for c in cs:
        if not isinstance(c, dict) or outcomes.require_numbers(c, ('fraction', 'diffusion')):
            return 'finite JSON component parameters required'
        g = c.get('windows')
        edges = c.get('edges')
        if not isinstance(g, list) or len(g) != 4 or any((type(w) != int or not 0 <= w <= 5 for w in g)) or (len(set(g)) != 4):
            return 'four distinct integer windows0..5 required'
        if not isinstance(edges, list) or len(edges) != 3:
            return 'three tree edges required'
        normalized = []
        for e in edges:
            if not isinstance(e, list) or len(e) != 2 or any((type(w) != int or w not in g for w in e)) or (e[0] == e[1]):
                return 'each edge joins two distinct occupied windows'
            normalized.append(tuple(sorted(e)))
        if len(set(normalized)) != 3:
            return 'distinct edges required'
        reached = {g[0]}
        for _ in range(3):
            for x, y in normalized:
                if x in reached or y in reached:
                    reached.update((x, y))
        if len(reached) != 4:
            return 'each graph must be connected'
        if not 0.1 <= c['fraction'] <= 0.6 or not 0.2 <= c['diffusion'] <= 1.4:
            return 'parameters outside public inference domain'
        omitted.extend(set(range(6)) - set(g))
    if sorted(omitted) != list(range(6)):
        return 'omitted pairs must partition all six windows'
    if abs(sum((c['fraction'] for c in cs)) - 1) > 1e-06:
        return 'fractions must sum to one'
    if a.get('diffusion_family') not in ('resolved', 'near_degenerate'):
        return 'unknown diffusion_family'
    return None

def submission_problem(a):
    problem = scientific_problem(a)
    if problem:
        return problem
    return None

def evaluate_episode(lab, answer):
    from phybench.core.discovery_result import is_model, evaluate as evaluate_response
    if is_model(answer):
        return evaluate_response(lab, answer)
    problem = submission_problem(answer)
    science = []
    evidence = []
    errors = {}
    diag = {}
    if not problem:
        truth = lab.truth()
        cs = sorted(answer['components'], key=lambda c: sorted(c['windows']))
        topology = True
        for k, (c, t) in enumerate(zip(cs, truth['components'])):
            topology = topology and sorted(c['windows']) == t['windows'] and (sorted((tuple(sorted(e)) for e in c['edges'])) == sorted((tuple(e) for e in t['edges'])))
            errors[f'fraction_{k}'] = abs(c['fraction'] - t['fraction'])
            errors[f'diffusion_{k}'] = abs(c['diffusion'] - t['diffusion'])
        science = [outcomes.check('spin_networks', topology), outcomes.check('diffusion_family', answer['diffusion_family'] == truth['diffusion_family'])] + [outcomes.check('accuracy_' + k, v <= (0.01 if k.startswith('fraction') else 0.02) + 1e-10) for k, v in errors.items()]
    r = result_only.result(lab, answer, checks=science, errors=errors, diagnostics=diag, problem=problem, verification_domain='calibrated four-spin dictionary, received six-window spectra and prospective validation')
    from phybench.core.evaluator_freeze import normalize
    return normalize(r)
EVALUATOR_VERSION = 'nmr_mixture_identification-result-only-v5.1-required-review-v1'


# Task-private response verification.
import copy

import math

import numpy as np

response_limits = {'integrals': (0.3, 0.001)}

def response_queries(seed, **options):
    r = np.random.default_rng(np.random.SeedSequence([int(seed), 3912241]))
    temperature_c = options.get('temperature_c')
    for anchor in (-1, 0, 1, 2, 3, 4, 5):
        for b in (0.0, 1.0, 2.0):
            yield dict(anchor=anchor, mixing_s=0.05, b_value=b, recovery_s=-1.0)
    for _ in range(32):
        anchor = int(r.integers(-1, 6))
        yield dict(anchor=anchor, mixing_s=float(r.uniform(0.005, 0.15)), b_value=float(r.uniform(0, 2)), recovery_s=-1.0 if anchor == -1 or r.random() < 0.3 else float(r.uniform(0, 5)))

def response_truth(lab, q):
    m = lab._model
    return dict(integrals=m.signal(q['anchor'], q['mixing_s'], q['b_value'], q['recovery_s']))

REFERENCE_ADDITIONAL = False
