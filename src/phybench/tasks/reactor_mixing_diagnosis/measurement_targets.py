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
    for entry in m.anomalies:
        (event, point) = entry[:2]
        inst = ('unreacted', 'tracer')[entry[2]]
        for row in rows:
            if row['instrument'] == inst and row.get('event') == event and (row.get('point') == point):
                take(row)
    return selected
