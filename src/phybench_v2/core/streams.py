"""Independent deterministic RNG streams enforcing L1/L2 and L3/L4 pairing.

Per B_review.md:
- L1 and L2 share base_rng (and noise_rng when noise is enabled).
- L3 and L4 share base_rng and mechanism_rng (and noise_rng when noise is enabled).
- anomaly_rng never depends on hidden difficulty labels.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass

DIFFICULTIES = ("L1", "L2", "L3", "L4")


def _derive_seed(*parts: object) -> int:
    payload = "|".join(str(p) for p in parts).encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], "big")


@dataclass(frozen=True)
class ExperimentStreams:
    """Four isolated random streams derived deterministically without cross-talk."""

    base_rng: random.Random
    mechanism_rng: random.Random
    noise_rng: random.Random
    anomaly_rng: random.Random
    seed: int
    task_id: str
    difficulty: str


def public_rng(seed: int, task_id: str) -> random.Random:
    """Public assignments must not encode the hidden law or observation mode."""
    return random.Random(_derive_seed(seed, task_id, "public-assignments-v1"))


def build_streams(
    seed: int,
    task_id: str,
    difficulty: str,
    *,
    base_salt: str = "base-v2",
    mechanism_salt: str = "mech-v2",
    noise_salt: str = "noise-v2",
    anomaly_salt: str = "anom-v2",
) -> ExperimentStreams:
    """Construct four independent streams.

    L1/L2 pair on law family 'known'; L3/L4 pair on law family 'unknown'.
    anomaly_rng depends only on (seed, task_id, anomaly_salt), never difficulty.
    """
    level = str(difficulty).strip().upper()
    if level not in DIFFICULTIES:
        raise ValueError(f"difficulty must be one of {DIFFICULTIES}, got {difficulty!r}")
    law_family = "known" if level in ("L1", "L2") else "unknown"
    return ExperimentStreams(
        base_rng=random.Random(_derive_seed(seed, task_id, law_family, base_salt)),
        mechanism_rng=random.Random(_derive_seed(seed, task_id, law_family, mechanism_salt)),
        noise_rng=random.Random(_derive_seed(seed, task_id, law_family, noise_salt)),
        anomaly_rng=random.Random(_derive_seed(seed, task_id, anomaly_salt)),
        seed=int(seed),
        task_id=str(task_id),
        difficulty=level,
    )
