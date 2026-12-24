"""Reference-only review using observed displays and the fitted response."""


def supplement(lab, draft, remember):
    if 'response_model' not in draft:
        return
    from phybench.core.discovery_result import validate
    model = validate(lab.task_id, draft['response_model'])
    lookup = {row['reading_id']: row for row in lab._displayed}
    for event in lab.events:
        if event.get('kind') != 'kinetic':
            continue
        for reading_id in event['reading_ids']:
            row = lookup[reading_id]
            if row['instrument'] != 'absorbance' or row.get('point') != 1:
                continue
            predicted = model.run({'substrate_mm': event['substrate'],
                                   'inhibitor_mm': event['inhibitor'],
                                   'time_s': event['duration'] / 2})['absorbance']
            if abs(row['value'] - float(predicted)) > .005:
                remember({'reading_id': str(reading_id)}, 'absorbance')
