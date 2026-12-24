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
    for r in lab._measurements:
        if r.get('displayed_refracted_angle_deg') is not None:
            add([r[k] for k in ('wavelength_nm', 'incident_side', 'incident_angle_deg')], r, r['displayed_refracted_angle_deg'], 'refracted_angle_deg', {'emission_id': str(r['emission_id'])}, floor=0.51)
            if 'cauchy_a' in a and 'cauchy_b_um2' in a:
                n = a['cauchy_a'] + a['cauchy_b_um2'] / (r['wavelength_nm'] / 1000.) ** 2
                sine = math.sin(math.radians(r['incident_angle_deg'])) * (n if r['incident_side'] == 'medium_to_air' else 1. / max(n, 1e-6))
                if abs(sine) < 1.:
                    pred = math.degrees(math.asin(sine))
                    if abs(r['displayed_refracted_angle_deg'] - pred) > 1.2:
                        remember({'emission_id': str(r['emission_id'])}, 'refracted_angle_deg')
