"""Carbon-isotopomer balances: glycolysis, PPP and reversible PGI.
Teaching steady-state subsystem; no isotope effects, biomass or compartments.
"""
from functools import lru_cache
import numpy as np
ATOM_MAPS = {'PGI': 'G6P abcdef <-> F6P abcdef', 'oxPPP': 'G6P abcdef -> pentose bcdef + CO2 a', 'TKT1': 'X5P abcde + R5P fghij -> GAP cde + S7P abfghij', 'TAL': 'S7P abcdefg + GAP hij -> F6P abchij + E4P defg', 'TKT2': 'X5P abcde + E4P fghi -> F6P abfghi + GAP cde', 'ALD_TPI': 'F6P abcdef -> GAP cba + GAP def'}
TRACERS = ('100000', '010000', '110000', '000001', '000111', '111111')
CHANNELS = {'GAP_full': ('GAP', (0, 1, 2)), 'GAP_C23': ('GAP', (1, 2)), 'GAP_C1': ('GAP', (0,)), 'R5P_full': ('R5P', (0, 1, 2, 3, 4)), 'F6P_full': ('F6P', tuple(range(6)))}

def marginal(a, positions):
    positions = tuple(positions)
    s = a.sum(axis=tuple((i for i in range(a.ndim) if i not in positions)))
    natural = sorted(positions)
    return s.transpose(tuple((natural.index(i) for i in positions)))

def input_distribution(pattern):
    p = np.array(1.0)
    for bit in pattern:
        q = 0.99 if bit == '1' else 0.0107
        p = np.multiply.outer(p, [1 - q, q])
    return p

def solve_pools(pattern, f, r, dilution=0.0, tolerance=2e-12):
    if pattern not in TRACERS or not 0 < f < 1 or (not 0 <= r <= 5) or (not 0 <= dilution < 0.7):
        raise ValueError('unsupported tracer or flux domain')
    feed = (1 - dilution) * input_distribution(pattern) + dilution * input_distribution('000000')
    g = feed.copy()
    h = feed.copy()
    q = (marginal(feed, (2, 1, 0)) + marginal(feed, (3, 4, 5))) / 2
    ald = 1 - f / 3
    for iteration in range(4000):
        x12 = marginal(g, (1, 2))
        r1 = marginal(g, (1,))
        e4 = marginal(g, (2, 3, 4, 5))
        tal = np.multiply.outer(np.multiply.outer(x12, r1), q)
        tkt = np.multiply.outer(x12, e4)
        nh = ((1 - f + r) * g + f / 3 * (tal + tkt)) / (r + ald)
        ng = (feed + r * h) / (1 + r)
        nq = ald / 2 * (marginal(h, (2, 1, 0)) + marginal(h, (3, 4, 5))) + f / 3 * marginal(g, (3, 4, 5))
        residual = max(float(np.max(abs(ng - g))), float(np.max(abs(nh - h))), float(np.max(abs(nq - q))))
        g, h, q = (ng, nh, nq)
        if residual < tolerance:
            break
    else:
        raise RuntimeError('isotope balance failed to converge')
    pools = {'G6P': g, 'F6P': h, 'GAP': q, 'R5P': marginal(g, (1, 2, 3, 4, 5))}
    if any((abs(float(a.sum()) - 1) > 1e-08 or float(a.min()) < -1e-12 for a in pools.values())):
        raise RuntimeError('isotopomer conservation failed')
    return (pools, {'iterations': iteration + 1, 'residual': residual})

def mass_distribution(pool, positions):
    a = marginal(pool, positions)
    result = np.zeros(len(positions) + 1)
    for index in np.ndindex(a.shape):
        result[sum(index)] += a[index]
    return result

@lru_cache(maxsize=256)
def _prediction_pools(pattern, f, r, dilution):
    return solve_pools(pattern, f, r, dilution)[0]

def predict(pattern, channel, f, r, dilution=0.0, inactive_pentose=0.0):
    if not 0 <= inactive_pentose < 0.7:
        raise ValueError('inactive pentose fraction outside model domain')
    pools = _prediction_pools(pattern, f, r, dilution)
    name, positions = CHANNELS[channel]
    pool = pools[name]
    if name == 'R5P':
        pool = (1 - inactive_pentose) * pool + inactive_pentose * marginal(input_distribution('000000'), (1, 2, 3, 4, 5))
    return mass_distribution(pool, positions)

class IsotopeModel:

    def __init__(self, seed, difficulty):
        rng = np.random.default_rng(np.random.SeedSequence([seed, 7241]))
        self.f = float(rng.uniform(0.2, 0.65))
        self.r = float(rng.uniform(0.8, 2.2)) if difficulty in ('L3', 'L4') else 0.0
        self.dilution = float(rng.uniform(0.03, 0.15))
        self.inactive_pentose = float(rng.uniform(0.05, 0.2))
        self._cache = {}

    def measure(self, pattern, channel):
        key = (pattern, channel)
        if key not in self._cache:
            self._cache[key] = predict(pattern, channel, self.f, self.r, self.dilution, self.inactive_pentose)
        return self._cache[key]

    def truth(self):
        return {'ox_flux': self.f, 'reverse_flux': self.r, 'feed_dilution': self.dilution, 'inactive_pentose': self.inactive_pentose, 'net_pgi': 1 - self.f, 'forward_pgi': 1 - self.f + self.r, 'gap_export': 2 - self.f / 3, 'network_class': 'strong_recycling' if self.r > 0.5 else 'limited_recycling'}
