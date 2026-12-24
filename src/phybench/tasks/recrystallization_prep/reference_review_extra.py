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
        if r['instrument'] == 'residue_mass_g':
            s = lab.residues[int(r['residue_id'])]
            add([s['solvent'], s['temperature']], r, floor=0.0002)
        elif r['instrument'] == 'purity_fraction':
            s = lab.samples[int(r['sample_id'])]
            add(['purity', s['batch_id']], r, floor=0.0002)
    for r in rows:
        if r['instrument'] == 'temperature_c' and 'probe_id' in r:
            calls = [c for c in lab._transcript if c.get('type') == 'tool_call' and c.get('name') == 'set_probe_temperature' and (c['sequence'] <= r['sequence'])]
            if calls and abs(r['value'] - calls[-1]['arguments']['temperature_c']) > 0.11:
                flag(r)

CUSTOM_GROUPING = True
