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
    for row in rows:
        if str(row.get('plate_id')) == str(m.tlc_anomaly_id) and row.get('component') == m.anomaly_component and (row['instrument'] == 'tlc_position_mm'):
            take(row)
    return selected
