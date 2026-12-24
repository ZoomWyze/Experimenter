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
    from phybench.tasks.competitive_adsorption_identification.model import advance
    parameters = a.get('parameters')
    if isinstance(parameters, (list, tuple)) and len(parameters) == 6:
        state = np.zeros((3, 3, 2))
        cartridge = None
        for event in lab.events:
            if event['cartridge'] != cartridge:
                cartridge = event['cartridge']
                state = np.zeros((3, 3, 2))
            (_, predicted, state) = advance(parameters, state, **event['condition'])
            for (index, rid) in enumerate(event['ids']):
                row = lookup[rid]
                if abs(row['value'] - float(predicted[index // 2, index % 2])) > 0.04:
                    flag(row)
