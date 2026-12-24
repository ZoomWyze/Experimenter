"""Pure forward calculations of supplied candidates; no lab instance access."""
from phybench.robot_free.measured_lab import number
from .model import Model, advance, LIMITS
from phybench.core.outcomes import require_numbers

def parameters(values):
    if not isinstance(values, list) or len(values) != 5:
        raise ValueError('five parameters required')
    if any(require_numbers({'value':v},('value',)) for v in values):raise ValueError('parameters must be finite JSON numbers')
    p = [number(v, *lim, 'parameter') for v, lim in zip(values, LIMITS)]
    if not (p[3:] == [0.0, 0.0] or (p[3] >= 0.005 and p[4] >= 0.05)):
        raise ValueError('history parameters must both be zero or both active')
    return p

def condition(pressure, crossflow, feed, duration):
    return dict(pressure=number(pressure, 4, 20, 'pressure'), crossflow=number(crossflow, 0.05, 0.3, 'crossflow'), feed=number(feed, 0, 50, 'feed'), duration=number(duration, 0.1, 2, 'duration'))

def candidate_response(parameters, history):
    p = globals()['parameters'](parameters)
    if not isinstance(history, list) or not 1 <= len(history) <= 12:
        raise ValueError('one to twelve history windows required')
    cs = [condition(**v) for v in history]
    z = 0.0
    out = []
    for c in cs:
        y, z = advance(p, z, **c)
        out.append(dict(collection_mass_g=float(y[0]), permeate_conductivity=float(y[1])))
    return dict(synthetic=out, source='supplied candidate parameters; no specimen access')
