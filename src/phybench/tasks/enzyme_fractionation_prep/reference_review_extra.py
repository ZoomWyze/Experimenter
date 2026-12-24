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
    for r in rows:
        if r['instrument'] in ('protein_abs', 'activity_zero', 'activity_endpoint'):
            s = lab.samples[r['sample']]
            add([s['batch'], s['revision']], r, floor=0.0003)

CUSTOM_GROUPING = True
