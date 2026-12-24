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
    if hasattr(m, '_anomaly_indices'):
        for row in lab._readings:
            if row['index'] in m._anomaly_indices:
                take(row, 'temperature_c')
    else:
        for row in lab._readings:
            if row['index'] == m._anomaly_index:
                take(row, 'temperature_c')
    return selected
