"""Pure forward calculations of supplied candidates; no lab instance access."""
from phybench.robot_free.measured_lab import number
from .physics import TransportModel, voltage, FAMILIES

def candidate_response(density_fast, density_slow, mobility_fast, mobility_slow, carrier_family, contact_mix, offset_mv, conditions, density_middle=0.0, mobility_middle=0.0):
    arguments = dict(density_fast=density_fast, density_slow=density_slow, mobility_fast=mobility_fast, mobility_slow=mobility_slow, carrier_family=carrier_family, contact_mix=contact_mix, offset_mv=offset_mv, conditions=conditions, density_middle=density_middle, mobility_middle=mobility_middle)
    params = {k: number(arguments[k], lo, hi, k) for k, lo, hi in [('density_fast', 0.2, 4), ('density_slow', 0.2, 4), ('mobility_fast', 1, 4), ('mobility_slow', 0.15, 0.9), ('contact_mix', -0.1, 0.1), ('offset_mv', -2, 2)]}
    if carrier_family not in FAMILIES:
        raise ValueError('choose two_electron, electron_hole or three_channel')
    nm = number(density_middle, 0, 4, 'density_middle')
    um = number(mobility_middle, 0, 1.6, 'mobility_middle')
    if carrier_family == 'three_channel':
        if nm < 0.2 or um < 0.7 or (not params['mobility_fast'] > um > params['mobility_slow']):
            raise ValueError('three_channel requires middle density 0.2..4, mobility 0.7..1.6 and fast > middle > slow')
    elif nm != 0 or um != 0:
        raise ValueError('two-channel families require middle density and mobility both zero')
    params.update(density_middle=nm, mobility_middle=um)
    if not isinstance(conditions, list) or not 1 <= len(conditions) <= 20:
        raise ValueError('conditions must contain 1 to 20 field/current pairs')
    pairs = []
    for row in conditions:
        if not isinstance(row, dict) or set(row) != {'field_t', 'current_ma'}:
            raise ValueError('each condition requires field_t and current_ma only')
        b = number(row['field_t'], -2, 2, 'field_t')
        i = number(row['current_ma'], -1, 1, 'current_ma')
        if abs(i) < 0.05:
            raise ValueError('use an absolute current of at least 0.05 mA')
        pairs.append((b, i))
    responses = []
    for b, i in pairs:
        x, y = voltage(b, i, carrier_family=carrier_family, **params)
        responses.append(dict(field_t=b, current_ma=i, longitudinal_mv=float(x), transverse_mv=float(y)))
    return {'synthetic_responses': responses, 'source': 'user-specified candidate parameters; not instrument measurements'}
