"""Fixed-node flexible string: six damped modes, shared analytical truth."""
import numpy as np
from pathlib import Path
from phybench.core.difficulty_config import load_difficulty_config
from .spec import TASK
PROFILE_X = np.linspace(0, 1, 25)
MODES = np.arange(1, 7)

def response(frequency, fundamental, damping, drive_mm=1.0):
    r = frequency / fundamental
    return drive_mm * np.sin(MODES * np.pi * 0.12) / (MODES ** 2 - r ** 2 + 2j * damping * MODES * r)

class StringModel:

    def __init__(self, seed, difficulty):
        self.config = load_difficulty_config(Path(__file__).parent, difficulty, version=TASK.metadata['version'])
        streams, params = (self.config['rng_streams'], self.config['sampling'])
        normal = np.random.default_rng(np.random.SeedSequence([seed, streams['normal']]))
        unusual = np.random.default_rng(np.random.SeedSequence([seed, streams['unusual']]))
        density_rng = {'normal': normal, 'unusual': unusual}[params['density_rng']]
        self.mu = float(density_rng.uniform(*params['linear_density_kg_m_range']))
        self.damping = float(normal.uniform(*params['damping_range']))
        self.bending_rigidity_nm2 = float(unusual.uniform(0.003, 0.006)) if difficulty in ('L3', 'L4') else 0.0
        self.noise = np.random.default_rng(np.random.SeedSequence([seed, streams['noise']]))

    def fundamental(self, length, force):
        return (force / self.mu) ** 0.5 / (2 * length)

    def profile(self, frequency, length, force, drive_mm):
        r = frequency / self.fundamental(length, force)
        bending = self.bending_rigidity_nm2 * np.pi ** 2 / (force * length ** 2)
        q = drive_mm * np.sin(MODES * np.pi * 0.12) / (MODES ** 2 + bending * MODES ** 4 - r ** 2 + 2j * self.damping * MODES * r)
        shape = np.sin(np.pi * np.outer(PROFILE_X, MODES)) @ q
        noise = self.config['noise']
        resolution = noise['displacement_resolution_mm']
        a = np.round((shape.real + np.zeros(25)) / resolution) * resolution
        b = np.round((-shape.imag + np.zeros(25)) / resolution) * resolution
        a[[0, -1]], b[[0, -1]] = (0, 0)
        return (a.tolist(), b.tolist())
