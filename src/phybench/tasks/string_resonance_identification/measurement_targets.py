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
    identifier = lab.anomaly_id
    identifiers = getattr(lab, 'anomaly_ids', None)
    for (index, row) in enumerate(rows):
        if identifiers is not None:
            if str(index) in identifiers:
                take(row)
        elif identifier is not None and (row['reading_id'] == str(identifier) or index == int(identifier)):
            take(row)
    return selected
