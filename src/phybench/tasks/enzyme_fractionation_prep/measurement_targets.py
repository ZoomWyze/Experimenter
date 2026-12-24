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
    inst = ('protein_abs', 'activity_zero', 'activity_endpoint')[lab.anomaly_channel]
    for row in rows:
        if lab.anomaly_used and row.get('event') == lab.anomaly_event and (row['instrument'] == inst):
            take(row)
    return selected
