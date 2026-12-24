"""Seeded mass-spring-damper model shared by both presentation tracks."""
from __future__ import annotations
import math
from typing import Any
import numpy as np
LEVELS = ('L1', 'L2', 'L3', 'L4')
FREQUENCY_RANGE_HZ = (2.0, 5.0)
DRIVE_RANGE_MM = (0.1, 0.3)
RESPONSE_FREQUENCIES_HZ = tuple((round(x, 1) for x in np.arange(2.0, 5.01, 0.1)))
DECAY_TIMES_S = tuple((round(x, 2) for x in np.arange(0.0, 0.81, 0.1)))

def normalize_difficulty(value: str | None) -> str:
    level = str(value or 'L1').strip().upper()
    if level not in LEVELS:
        raise ValueError('difficulty must be L1, L2, L3, or L4')
    return level

class DampedOscillatorModel:
    """Linear oscillator; L3/L4 add a parallel elastic feedthrough response."""

    def __init__(self, *, seed: int, difficulty: str | None=None):
        self.seed = int(seed)
        self.difficulty = normalize_difficulty(difficulty)
        self._public_rng = np.random.default_rng(np.random.SeedSequence([self.seed, 31001]))
        self._hidden_rng = np.random.default_rng(np.random.SeedSequence([self.seed, 31002, 0 if self.difficulty not in ('L3', 'L4') else 2]))
        self._noise_rng = np.random.default_rng(np.random.SeedSequence([self.seed, 31003, 0 if self.difficulty not in ('L3', 'L4') else 2]))
        self.natural_frequency_hz = float(self._hidden_rng.uniform(2.45, 4.35))
        damping_range = (0.055, 0.12)
        self.damping_ratio = float(self._hidden_rng.uniform(*damping_range))
        self.feedthrough = float(self._hidden_rng.uniform(0.4, 0.7)) if self.difficulty in ('L3', 'L4') else 0.0
        self.public: dict[str, Any] = {'goal': 'identify the oscillator natural frequency and damping from free decay and driven response', 'drive_frequency_range_hz': list(FREQUENCY_RANGE_HZ), 'drive_frequency_step_hz': 0.1, 'drive_displacement_mm_range': list(DRIVE_RANGE_MM), 'decay_initial_envelope_mm': 1.0, 'decay_times_s': list(DECAY_TIMES_S), 'resolutions': {'frequency_hz': 0.01, 'amplitude_mm': 0.001, 'phase_deg': 0.1, 'time_s': 0.01}, 'maximum_tool_requests': 200}

    def response(self, frequency_hz: float, drive_mm: float) -> tuple[float, float]:
        ratio = float(frequency_hz) / self.natural_frequency_hz
        denominator = math.sqrt((1.0 - ratio * ratio) ** 2 + (2.0 * self.damping_ratio * ratio) ** 2)
        amplitude = float(drive_mm) / max(denominator, 1e-12)
        phase = math.degrees(math.atan2(2.0 * self.damping_ratio * ratio, 1.0 - ratio * ratio))
        transfer = 1 / complex(1 - ratio * ratio, 2 * self.damping_ratio * ratio) + self.feedthrough
        return (float(drive_mm) * abs(transfer), math.degrees(-np.angle(transfer)))

    def decay(self) -> list[float]:
        omega = 2.0 * math.pi * self.natural_frequency_hz
        noise = np.zeros(len(DECAY_TIMES_S))
        values = []
        for time_s, error in zip(DECAY_TIMES_S, noise):
            value = math.exp(-self.damping_ratio * omega * time_s) + float(error)
            values.append(max(0.0, round(value, 3)))
        return values

    def displayed_response(self, frequency_hz: float, drive_mm: float) -> tuple[float, float]:
        amplitude, phase = self.response(frequency_hz, drive_mm)
        amplitude += float(0.0)
        phase += float(0.0)
        return (max(0.0, round(amplitude, 3)), round(phase, 1))

    def truth(self) -> dict[str, Any]:
        return {'natural_frequency_hz': self.natural_frequency_hz, 'damping_ratio': self.damping_ratio, 'feedthrough': self.feedthrough, 'damping_regime': 'elastic_feedthrough' if self.feedthrough else 'baseline'}
