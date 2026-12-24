"""Task-owned fitted-reference adapter."""
import types
import numpy as np
from scipy.optimize import least_squares
from phybench.robot_free.reference_encodings import encode

def estimate_original(task, a, lab):
    m = types.SimpleNamespace()
    from phybench.tasks.membrane_transport_identification.inference import fit as fit_transport
    from phybench.tasks.membrane_transport_identification.model import advance
    repeats = []
    for _ in range(3):
        for (name, kwargs) in [('install_coupon', {}), ('load_feed', {'concentration': 0.0}), ('set_pressure', {'pressure': 20.0}), ('set_crossflow', {'crossflow': 0.1}), ('acquire', {'duration': 2.0})]:
            r = getattr(lab, name)(**kwargs)
            assert r['success'], r
        repeats.append(lab.events[-1]['ids'])
    displayed = lab.reference_readings()
    records = []
    for event in lab.events:
        values = {row['instrument']: row['value'] for row in displayed if row['reading_id'] in event['ids']}
        records.append([event['coupon'], event['condition'], np.array([values['collection_mass'], values['permeate_conductivity']])])
    readings = {row['reading_id']: row for row in displayed}
    medians = {name: float(np.median([next((readings[rid]['value'] for rid in ids if readings[rid]['instrument'] == name)) for ids in repeats])) for name in ('collection_mass', 'permeate_conductivity')}
    for row in records:
        if row[1]['feed'] == 0.0 and row[1]['pressure'] == 20.0 and (row[1]['duration'] == 2.0):
            row[2] = np.array([medians['collection_mass'], medians['permeate_conductivity']])
    family = 'history_dependent' if a['parameters'][3] > 0 else 'stationary'
    fit_data = [(coupon, condition, values, True) for (coupon, condition, values) in records]
    errors = []
    state = 0.0
    coupon_id = None
    for (coupon, condition, observed, _) in fit_data:
        if coupon != coupon_id:
            state = 0.0
            coupon_id = coupon
        (predicted, state) = advance(a['parameters'], state, **condition)
        errors.append(float(np.max(abs((predicted - observed) / 0.001))))
    typical = float(np.median(errors))
    cutoff = max(8.0, 5.0 * typical)
    excluded = {index for (index, error) in enumerate(errors) if error > cutoff}
    if excluded:
        fit_data = [(coupon, condition, values, index not in excluded) for (index, (coupon, condition, values, _)) in enumerate(fit_data)]
    fitted = fit_transport(fit_data, family)
    m.parameters = fitted['parameters']
    return encode(task, m)
