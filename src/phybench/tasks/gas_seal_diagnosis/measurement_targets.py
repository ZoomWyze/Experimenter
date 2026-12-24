"""Private task-owned observation localization."""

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
    inst = 'pressure_kpa'
    for index in m.anomalies:
        if index < len(lab.records):
            ids = set(lab.records[index]['ids'])
            for row in rows:
                if row['reading_id'] in ids and row['instrument'] == inst:
                    take(row)
    return selected
