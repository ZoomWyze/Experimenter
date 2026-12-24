"""Exact isotropic mixing of three overlapping four-spin systems, not chemical-name inference.
Calibrated teaching spin Hamiltonian; no intercomponent transfer or exchange.
"""
from functools import lru_cache
import itertools
import numpy as np
J_HZ = 7.5
WINDOWS = tuple(range(6))

def trees():
    result = []
    for code in itertools.product(range(4), repeat=2):
        degree = [1 + code.count(i) for i in range(4)]
        edges = []
        for node in code:
            leaf = next((i for i in range(4) if degree[i] == 1))
            edges.append(tuple(sorted((leaf, node))))
            degree[leaf] -= 1
            degree[node] -= 1
        edges.append(tuple((i for i in range(4) if degree[i] == 1)))
        result.append(tuple(sorted(edges)))
    return tuple(result)
TREES = trees()

def spin_operators():
    pauli = [np.array([[0, 1], [1, 0]], complex) / 2, np.array([[0, -1j], [1j, 0]], complex) / 2, np.diag([0.5, -0.5]).astype(complex)]
    result = []
    for axis in pauli:
        ops = []
        for i in range(4):
            a = np.ones((1, 1), complex)
            for j in range(4):
                a = np.kron(a, axis if i == j else np.eye(2))
            ops.append(a)
        result.append(ops)
    return result
OPS = spin_operators()

@lru_cache(maxsize=4096)
def transfer(edges, seconds, group=(0, 1, 2, 3)):
    h = np.zeros((16, 16), complex)
    for i, j in edges:
        a, b = (group[i], group[j])
        coupling = 5 + 0.71 * (a + b) + 0.37 * abs(a - b)
        for axis in OPS:
            h += 2 * np.pi * coupling * (axis[i] @ axis[j])
    energy, v = np.linalg.eigh(h)
    u = v * np.exp(-1j * energy * seconds) @ v.conj().T
    z = OPS[2]
    answer = np.array([[np.trace(z[j] @ u @ z[i] @ u.conj().T).real / 4 for i in range(4)] for j in range(4)])
    if np.max(abs(answer.sum(axis=0) - 1)) > 1e-10:
        raise RuntimeError('spin magnetization conservation failed')
    return answer

class NmrModel:

    def __init__(self, seed, difficulty):
        rng = np.random.default_rng(np.random.SeedSequence([seed, 9917]))
        perm = list(map(int, rng.permutation(6)))
        self.groups = sorted([sorted(set(range(6)) - set(perm[i:i + 2])) for i in (0, 2, 4)])
        self.edges = [TREES[int(rng.integers(16))] for _ in range(3)]
        weights = rng.uniform(0.2, 0.5, 3)
        self.fractions = weights / weights.sum()
        self.diffusion = [float(rng.uniform(0.35, 0.5)), float(rng.uniform(0.7, 0.85)), float(rng.uniform(1.05, 1.2))]
        if difficulty not in ('L3', 'L4'):
            common = float(rng.uniform(0.65, 0.85))
            self.diffusion = [common] * 3
        self.t1 = [rng.uniform(0.5 + q * 0.4, 1.0 + q * 0.4, 4) for q in range(3)]
        self.scale = 1000.0

    def signal(self, anchor, mixing_s, b_value, recovery_s):
        result = np.zeros(6)
        for k, group in enumerate(self.groups):
            fraction = self.fractions[k]
            if anchor == -1:
                values = np.ones(4)
            elif anchor in group:
                i = group.index(anchor)
                values = transfer(self.edges[k], float(mixing_s), tuple(group))[:, i].copy()
                if recovery_s >= 0:
                    values *= 1 - 2 * np.exp(-recovery_s / self.t1[k][i])
            else:
                continue
            result[group] += fraction * np.exp(-b_value * self.diffusion[k]) * values
        return self.scale * result

    def truth(self):
        return {'components': [{'windows': g, 'edges': [[g[i], g[j]] for i, j in e], 'fraction': float(self.fractions[k]), 'diffusion': self.diffusion[k]} for k, (g, e) in enumerate(zip(self.groups, self.edges))], 'diffusion_family': 'resolved' if max(self.diffusion) - min(self.diffusion) > 0.1 else 'near_degenerate'}
