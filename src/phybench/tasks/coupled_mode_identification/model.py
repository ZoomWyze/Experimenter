"""Passive linear network with known mass-proportional damping.
Two visible coordinates; a disconnected hidden stiffness is not scored.
"""
import numpy as np
MASSES = np.array([0.25, 0.3, 0.18])
DAMPING_RATE = 0.1

def stiffness(parameters):
    k1, k2, k12, k23, k3 = parameters
    return np.array([[k1 + k12, -k12, 0.0], [-k12, k2 + k12 + k23, -k23], [0.0, -k23, k3 + k23]])

def response(parameters, frequency, drive, force, added_mass=0.0):
    masses = MASSES.copy()
    masses[0] += added_mass
    w = 2 * np.pi * frequency
    matrix = stiffness(parameters) - np.diag(w * w * masses) + 1j * w * DAMPING_RATE * np.diag(masses)
    excitation = np.zeros(3)
    excitation[drive] = force
    return np.linalg.solve(matrix, excitation)[:2] * 1000.0

class CoupledModel:

    def __init__(self, seed, difficulty):
        rng = np.random.default_rng(np.random.SeedSequence([seed, 619, 0 if difficulty in ('L1', 'L2') else 1]))
        self.parameters = [float(rng.uniform(14, 22)), float(rng.uniform(17, 26)), float(rng.uniform(5, 10)), 0.0, 10.0]
        self.family = 'two_visible_modes'
        if difficulty in ('L3', 'L4'):
            self.family = 'coupled_attachment'
            self.parameters[3:] = [float(rng.uniform(4, 8)), float(rng.uniform(7, 13))]

    def measure(self, frequency, drive, force, added_mass):
        return response(self.parameters, frequency, drive, force, added_mass)

    def truth(self):
        k1, k2, k12, k23, k3 = self.parameters
        return dict(response_family=self.family, k1_n_m=k1, k2_n_m=k2, k12_n_m=k12, k23_n_m=k23, k3_n_m=k3 if k23 else 0.0)
