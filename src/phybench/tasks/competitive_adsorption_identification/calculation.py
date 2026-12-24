"""Pure forward calculations of supplied candidates; no lab instance access."""
from phybench.robot_free.measured_lab import number
from .model import Model, advance
import numpy as np
import math

def valid_parameters(values):
    if not isinstance(values, list) or len(values) != 6:
        raise ValueError('six parameters required')
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in values):
        raise ValueError('parameters must be finite JSON numbers')
    return [number(v, *limits, 'parameter') for v, limits in zip(values, [(0.5, 1.1), (1, 4), (3, 9), (0.4, 1.4), (0, 0.5), (0, 0.12)])]

def valid_condition(feed_a, feed_b, flow, duration):
    return dict(feed_a=number(feed_a, 0, 1.2, 'feed_a'), feed_b=number(feed_b, 0, 1.2, 'feed_b'), flow=number(flow, 0.02, 0.08, 'flow'), duration=number(duration, 0.5, 30, 'duration'))

def candidate_response(parameters, history):
    p = valid_parameters(parameters)
    if not isinstance(history, list) or not 1 <= len(history) <= 8:
        raise ValueError('one to eight history segments required')
    conditions = [valid_condition(**c) for c in history]
    state = np.zeros((3, 3, 2))
    out = []
    for c in conditions:
        t, y, state = advance(p, state, **c)
        out.append(dict(times_min=t.tolist(), effluent_a=y[:, 0].tolist(), effluent_b=y[:, 1].tolist()))
    return dict(synthetic=out, source='candidate integration from fresh cartridge; not measurements')
