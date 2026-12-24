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
    from phybench.tasks.reactor_mixing_diagnosis.reference_agent import CONDITIONS
    from phybench.tasks.reactor_mixing_diagnosis.model import advance
    h = 1 / a['pocket_resistance_coefficients'][0]
    p = [a['reaction_rate'], a['mixing_l_min'], h, a['pocket_resistance_coefficients'][1] * h]
    for (j, (flow, feed, speed, pulse, duration)) in enumerate(CONDITIONS):
        state = np.zeros((3, 4))
        state[:2, 3] = pulse
        for e in lab.events[3 * j:3 * j + 3]:
            (_, states, out) = advance(p, state, **e['condition'])
            state = states[-1]
            for r in [lookup[rid] for rid in e['ids']]:
                if r['instrument'] in ('unreacted', 'tracer') and abs(r['value'] - out[r['point'], 0 if r['instrument'] == 'unreacted' else 3]) > 0.001:
                    flag(r)
