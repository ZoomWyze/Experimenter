"""Final model queries, independent of agent acquisition history."""
import numpy as np
from .model import HEIGHT_MIN_M, HEIGHT_MAX_M
from .contract import TASK_PROMPT as PROMPT

POSITION_RMS_M = .01
POSITION_MAX_M = .025
ACCELERATION_WINDOW_S = .15
ACCELERATION_RELATIVE_RMS = .10


def verification_queries(lab, verification_seed=None):
    seed = lab.seed if verification_seed is None else int(verification_seed)
    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 728193]))
    horizon = .9*lab._model.longest_fall_s()
    heights = rng.uniform(HEIGHT_MIN_M, HEIGHT_MAX_M, 8)
    queries = [(HEIGHT_MAX_M, float(t), HEIGHT_MAX_M-float(lab._model.displacement(t)))
               for t in np.linspace(0., horizon, 181)]
    for height in heights:
        duration = min(horizon, .95*lab._model.flight_time(height))
        times = np.concatenate([rng.uniform(lo,hi,3) for lo,hi in ((.05,.35),(.35,.65),(.65,1.))])*duration
        queries.extend((float(height), float(t), float(height-lab._model.displacement(t))) for t in times)
    return queries


def displacement(coefficients, times):
    t = np.asarray(times, dtype=float)
    with np.errstate(over='ignore',invalid='ignore'):
        return np.polynomial.polynomial.polyval(t, [0.,0.]+[a/((i+1)*(i+2)) for i,a in enumerate(coefficients)])


def window_means(coefficients, starts, width=ACCELERATION_WINDOW_S):
    starts = np.asarray(starts, dtype=float)
    integral = [0.] + [a/(i+1) for i,a in enumerate(coefficients)]
    with np.errstate(over='ignore', invalid='ignore'):
        return (np.polynomial.polynomial.polyval(starts+width,integral)-np.polynomial.polynomial.polyval(starts,integral))/width
