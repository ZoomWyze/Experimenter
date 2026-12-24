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
    disturbance_index = getattr(lab, '_outlier_display_index', None)
    for row in lab._measurements:
        if row.get('is_outlier'):
            selected.append({'observation': {'emission_id': str(row['emission_id'])}, 'quantity': 'refracted_angle_deg'})
    if not selected and disturbance_index is not None and (len(lab._measurements) > disturbance_index):
        row = lab._measurements[disturbance_index]
        if row.get('displayed_refracted_angle_deg') is not None:
            selected.append({'observation': {'emission_id': str(row['emission_id'])}, 'quantity': 'refracted_angle_deg'})
    return selected
