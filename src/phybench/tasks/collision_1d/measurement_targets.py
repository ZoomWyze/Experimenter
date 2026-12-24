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
    anomaly_id = getattr(lab, '_anomaly_event_id', None)
    if not anomaly_id and lab.difficulty in ('L2', 'L4') and getattr(lab, '_trials', None):
        truth = lab.evaluation_truth() if hasattr(lab, 'evaluation_truth') else lab.truth()
        anomaly_id = truth.get('anomaly_event_id')
    if anomaly_id:
        selected.append({'observation': {'event_id': anomaly_id}, 'quantity': 'beam_times_s'})
    return selected
