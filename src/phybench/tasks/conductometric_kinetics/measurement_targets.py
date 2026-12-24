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
    identifier = getattr(m, 'anomaly_id', None)
    identifiers = getattr(m, 'anomaly_ids', None)
    for (index, row) in enumerate(rows):
        if identifiers is not None:
            if row['reading_id'] in identifiers:
                take(row)
        elif identifier is not None and row['reading_id'] == str(identifier):
            take(row)
    return selected
