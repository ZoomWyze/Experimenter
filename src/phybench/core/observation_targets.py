"""Private event-channel localization helpers."""

def event_channel_targets(lab, channels, row_filter=None):
    if lab.difficulty not in ('L2', 'L4'):
        return []
    events = getattr(lab, 'events', None)
    if events is None:
        events = getattr(getattr(lab, '_model', None), 'events', [])
    selected = []
    for event in events:
        if not event.get('anomaly'):
            continue
        ids = set(event['reading_ids'])
        for row in getattr(lab, '_displayed', []):
            if row['reading_id'] not in ids or row['instrument'] not in channels:
                continue
            if row_filter is not None and not row_filter(row, event):
                continue
            selected.append({'observation': {'reading_id': str(row['reading_id'])},
                             'quantity': row['instrument']})
    return selected
