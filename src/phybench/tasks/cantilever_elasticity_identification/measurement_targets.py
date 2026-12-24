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
    anomalies = getattr(m, 'anomalies', None)
    if anomalies:
        anomaly_set = {str(x) for x in anomalies}
        for row in rows:
            rid = str(row.get('reading_id', ''))
            if row['instrument'] == 'deflection_mm' and (rid in anomaly_set or rid.split(':')[-1] in anomaly_set):
                take(row)
        return selected
    identifier = getattr(m, 'anomaly_id', None)
    identifiers = None
    for (index, row) in enumerate(rows):
        if identifier is not None and (row['reading_id'] == str(identifier) or False or (row['instrument'] == 'deflection_mm' and str(row.get('reading_id', '')).endswith(':' + str(identifier)))):
            take(row)
    return selected
