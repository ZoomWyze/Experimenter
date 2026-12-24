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
    from phybench.tasks.rc_circuit_fault.model import response, REFERENCE_OHM
    for e in lab.records:
        if not e['before_repair']:
            continue
        resistance = a['resistance_ohm'] if e['selection'] == 'device' else REFERENCE_OHM
        contact = a['contact_resistance_ohm'] if e['selection'] == 'device' else 0.0
        (g, q) = a['leak_current_coefficients']
        predicted = a['sensor_offset_v'] + response(resistance + contact, e['supply_v'], 0.0, e['elapsed_s'], a['capacitance_uf'] * 1e-06, g * 1e-06, q * 1e-06)
        for rid in e['ids']:
            r = lookup[rid]
            if r['instrument'] == 'capacitor_v' and abs(r['value'] - predicted) > 0.015:
                flag(r)
    for r in rows:
        if r['instrument'] == 'capacitor_v' and r.get('condition') == 'reset':
            add('reset', r)

CUSTOM_GROUPING = True
