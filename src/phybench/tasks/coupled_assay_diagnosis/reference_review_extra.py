"""Task-owned supplemental reference review."""
from collections import Counter, defaultdict
import math
import numpy as np

def supplement(lab, a, remember, add):
    t = lab.task_id
    rows = getattr(lab, '_displayed', [])
    lookup = {r['reading_id']: r for r in rows if 'reading_id' in r}

    def flag(r, q=None, obs=None):
        remember(obs or {'reading_id': str(r['reading_id'])}, q or r['instrument'])
    from phybench.tasks.coupled_assay_diagnosis.model import progress
    coeff = a['reporter_rate_coefficients']
    capacity = 1 / coeff[1]
    q = coeff[2] * capacity
    p = [a['vmax'], a['activation_s'], capacity, q]
    for e in lab.events:
        actual = [lookup[rid] for rid in e['ids'] if lookup[rid]['instrument'] == 'absorbance']
        pred = progress(p, **e['condition'])[1][3]
        for (r, v) in zip(actual, pred):
            if abs(r['value'] - v) > 0.001:
                flag(r)
