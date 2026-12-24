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
    from phybench.tasks.gas_seal_diagnosis.model import R, TEMPERATURE_K, AMBIENT_PA
    amount = a['initial_gas_amount_mol']
    (k0, k1) = a['leak_conductance_coefficients']
    previous = 0.0
    rt = R * TEMPERATURE_K
    for e in lab.records:
        if not e['before_repair']:
            continue
        dt = e['time'] - previous
        volume = e['total_volume'] * 1e-06
        excess = amount * rt / volume - AMBIENT_PA
        decay = math.exp(-k0 * rt * dt / volume)
        factor = -math.expm1(-k0 * rt * dt / volume) / k0 if k0 > 1e-25 else rt * dt / volume
        pressure = AMBIENT_PA + excess * decay / (1 + k1 * abs(excess) / AMBIENT_PA * factor)
        amount = pressure * volume / rt
        previous = e['time']
        if abs(e['pressure'] - pressure / 1000) > 0.3:
            for rid in e['ids']:
                if lookup[rid]['instrument'] == 'pressure_kpa':
                    flag(lookup[rid])
