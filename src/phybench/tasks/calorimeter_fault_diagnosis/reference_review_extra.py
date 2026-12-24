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
    for e in lab.records:
        if e['t'] == 0 and abs(e['value'] - 20.0) > 0.1:
            for rid in e['ids']:
                if lookup[rid]['instrument'] == 'temperature':
                    flag(lookup[rid])
