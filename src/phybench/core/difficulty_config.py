"""Load private, reviewable task parameters without publishing them to candidates."""
from __future__ import annotations

import json
import math
from pathlib import Path


def load_difficulty_config(task_directory: str | Path, difficulty: str | None, *, version: str) -> dict:
    directory = Path(task_directory)
    level = str(difficulty or "L1").upper()
    from phybench.tasks import get_task
    if level not in get_task(directory.name).metadata.get("difficulties", ("L1", "L2", "L3", "L4")):
        raise ValueError("unsupported experiment configuration")
    path = directory / "configs" / f"{level.lower()}.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    expected = {"schema_version": 1, "task": directory.name, "difficulty": level, "version": version}
    if not isinstance(config, dict) or any(config.get(key) != value for key, value in expected.items()):
        raise ValueError(f"configuration identity/version mismatch: {path}")
    for section in ("rng_streams", "sampling", "noise", "anomaly"):
        if not isinstance(config.get(section), dict):
            raise ValueError(f"missing configuration section {section}: {path}")
    if type(config["anomaly"].get("enabled")) is not bool:
        raise ValueError(f"anomaly.enabled must be boolean: {path}")

    def validate(value, location):
        if isinstance(value, dict):
            for key, item in value.items():
                if key.endswith('_range') and not isinstance(item, list) and item is not None:
                    raise ValueError(f"invalid numeric range {location}.{key}: {path}")
                if key.endswith('_sd') and (isinstance(item, bool) or not isinstance(item, (int, float)) or item < 0):
                    raise ValueError(f"invalid standard deviation {location}.{key}: {path}")
                if '_resolution_' in key and (isinstance(item, bool) or not isinstance(item, (int, float)) or item <= 0):
                    raise ValueError(f"invalid resolution {location}.{key}: {path}")
                validate(item, f"{location}.{key}")
        elif isinstance(value, list):
            if location.endswith("_range") and (len(value) != 2 or any(
                    isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                    for v in value) or value[0] > value[1]):
                raise ValueError(f"invalid numeric range {location}: {path}")
            for item in value:
                validate(item, location)
        elif isinstance(value, (int, float)) and not math.isfinite(value):
            raise ValueError(f"non-finite parameter {location}: {path}")

    validate(config, "config")
    if any(type(value) is not int or value < 0 for value in config['rng_streams'].values()):
        raise ValueError(f"RNG stream identifiers must be nonnegative integers: {path}")
    # Deliberately uncached: each experiment binds an independent effective config.
    return config
