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
    inst = ('gc_ester', 'gc_alcohol')[lab.anomaly_channel]
    eligible = [e for e in lab.assays if e['kind'] == 'reaction']
    actual_event = eligible[lab.anomaly_event]['index'] if lab.anomaly_used and len(eligible) > lab.anomaly_event else None
    for row in rows:
        if actual_event is not None and row.get('event') == actual_event and (row['instrument'] == inst):
            take(row)
    return selected
