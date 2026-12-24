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
        if r['instrument'] == 'water_mass_mg':
            add(['water', r['setting_ul']], r, floor=0.11)
        elif r['instrument'] == 'absorbance_595':
            tube = lab.tubes[int(r['tube_id'])]
            add([tube[k] for k in ('source', 'setting_ul', 'spike_ul', 'revision')], r, floor=0.0002)

CUSTOM_GROUPING = True
