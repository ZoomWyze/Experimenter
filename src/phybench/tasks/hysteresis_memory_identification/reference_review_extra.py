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
    from phybench.tasks.hysteresis_memory_identification.model import HysteresisModel
    from phybench.tasks.hysteresis_memory_identification.model import MU0
    model = a.get('response_model', {}).get('constants', {})
    m = HysteresisModel(0, 'L1')
    m.up = np.array(model.get('up', a['up_fields']))
    m.down = np.array(model.get('down', a['down_fields']))
    m.weights = np.array(model.get('w', [a['component_t']] * 4))
    m.tau = model.get('tau', a['tau_s'])
    m.polarization = -float(sum(m.weights))
    plateaus = np.array([(-4 + 2 * i) * m.weights[0] for i in range(5)])
    for e in lab.events:
        if e['kind'] == 'reference':
            continue
        rr = [lookup[rid] for rid in e['reading_ids']]
        points = e['points']
        step = e['duration'] / (points - 1)
        field = np.linspace(e['start'], e['target'], points)
        predicted = np.array([m.advance(h, step if i else 0.0)[1] for (i, h) in enumerate(field)])
        if e['start'] == e['target']:
            continue
        flux = np.array([row['value'] for row in rr[1::2]])
        for idx in range(1, points - 1):
            if m.tau == 0:
                delta = float(np.min(abs(flux[idx] - MU0 * field[idx] - plateaus)))
            else:
                residual = flux - predicted
                delta = float(residual[idx] - 0.5 * (residual[idx - 1] + residual[idx + 1]))
            if 0.006 < delta < 0.03:
                flag(rr[2 * idx + 1])
