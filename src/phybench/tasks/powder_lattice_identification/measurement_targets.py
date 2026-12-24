"""Private task-owned observation localization."""
from phybench.core.sparse_observation import sparse_fault

def private_measurement_targets(lab):
    if lab.difficulty not in ('L2', 'L4'):
        return []
    m = getattr(lab, '_model', None)
    rows = getattr(lab, '_displayed', [])
    events = getattr(lab, 'events', None)
    if events is None:
        events = getattr(m, 'events', [])
    selected = []

    def take(row, quantity=None):
        selected.append({'observation': {'reading_id': str(row['reading_id'])}, 'quantity': quantity or row['instrument']})
    es = [e for e in lab.events if e['sample'] == 'unknown']
    faulty = {e['index'] for (i, e) in enumerate(es) if sparse_fault(lab.seed, 'powder_lattice_identification', i)}
    for row in rows:
        if row.get('event') in faulty and row.get('peak') == 0:
            take(row)
    return selected
