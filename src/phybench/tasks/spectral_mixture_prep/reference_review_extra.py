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
    from phybench.tasks.spectral_mixture_prep.model import STANDARD_MM, WAVELENGTHS
    blank = np.array([next((r['value'] for r in rows if r.get('sample_id') == 0 and r.get('wavelength_nm') == w)) for w in WAVELENGTHS])
    standards = [np.array([next((r['value'] for r in rows if r.get('sample_id') == sid and r.get('wavelength_nm') == w)) for w in WAVELENGTHS]) for sid in (1, 2)]
    response = np.column_stack([v - blank for v in standards]) / STANDARD_MM
    calibration = getattr(lab, '_reference_photometer_calibration', None)
    curvature = 0.0
    if calibration is not None:
        (blank, response, curvature) = calibration
    for s in lab.samples:
        if s['source'] not in ('stock_a', 'stock_b'):
            continue
        rr = [r for r in rows if r.get('sample_id') == s['id']]
        aliquot = next((r['value'] for r in rr if r['instrument'] == 'aliquot_ml'))
        volume = next((r['value'] for r in rr if r['instrument'] == 'sample_volume_ml'))
        pair = np.array(a['stock_a_mm' if s['source'] == 'stock_a' else 'stock_b_mm'])
        signal = response @ pair * aliquot / volume
        expected = np.clip(blank + signal + curvature * signal ** 2, 0.0, 1.5)
        for r in rr:
            if r['instrument'] == 'absorbance' and abs(r['value'] - expected[list(WAVELENGTHS).index(r['wavelength_nm'])]) > 0.008:
                flag(r)

CUSTOM_GROUPING = True
