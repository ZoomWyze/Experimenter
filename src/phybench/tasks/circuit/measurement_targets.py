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
    anomaly_indices = getattr(m, '_anomaly_indices', None)
    if anomaly_indices is None:
        anomaly_indices = {m._anomaly_index} if getattr(m, '_anomaly_index', -1) >= 0 else set()
    for row in lab._readings:
        if row['index'] in anomaly_indices:
            take(row, 'voltage_v')
    return selected
