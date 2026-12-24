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
    from phybench.tasks.ammeter_calibration_fault.model import REFERENCE_OHM, RANGES
    for r in lab.records:
        if not r['revision']:
            x = r['reference_v'] / REFERENCE_OHM / RANGES[r['range_name']]
            predicted = np.polynomial.polynomial.polyval(x, a['response_coefficients'][r['range_name']])
        elif r['source_setting'] == 0:
            predicted = 0.0 if a['fault_type'] == 'zero_offset' else a['zero_offset_div']
        else:
            continue
        if abs(r['deflection'] - predicted) > 0.3:
            remember({'reading_id': r['deflection_id']}, 'deflection_div')
