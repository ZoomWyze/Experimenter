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
    from phybench.core.discovery_result import validate
    model = validate(t, a['response_model'])
    for sample in list(lab.samples):
        for r in sample['readings']:
            volume = r['burette_reading_ml'] - sample['initial_reading_ml']
            expected = model.run({'delivered_ml': volume})['ph']
            spread = max(abs(model.run({'delivered_ml': max(0, volume - 0.01)})['ph'] - expected), abs(model.run({'delivered_ml': volume + 0.01})['ph'] - expected))
            delta = abs(r['ph_display'] - expected)
            if delta <= 0.03:
                continue
            if spread > 0.02:
                lab.prepare_sample()
                remaining = round(volume / 0.05) * 0.05
                while remaining > 0.001:
                    dose = min(25.0, remaining)
                    reply = lab.add_titrant(dose)
                    if not reply['success']:
                        raise RuntimeError(reply['message'])
                    remaining = round(remaining - dose, 8)
                other = lab.samples[-1]['readings'][-1]['ph_display'] if volume else lab.samples[-1]['initial_ph_display']
                if abs(r['ph_display'] - other) > 0.03:
                    flag(r, 'ph')
            elif delta > 0.05:
                flag(r, 'ph')
