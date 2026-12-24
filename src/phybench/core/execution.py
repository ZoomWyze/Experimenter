"""Shared execution limits and durable episode artifacts."""

from __future__ import annotations

import json
from pathlib import Path
from .durable import atomic_bytes

MAX_TOOL_REQUESTS = 200
EXECUTION_PROTOCOL = "ai4s-experimenter.episode.v2"


def request_count(lab) -> int:
    """Return the episode-wide request count, including calls outside lab tools."""
    recorded = getattr(lab, "_execution_tool_requests", None)
    if isinstance(recorded, int) and not isinstance(recorded, bool) and recorded >= 0:
        return recorded
    from .scoring import tool_calls
    return len(tool_calls(lab))


def record_tool_request(lab) -> int:
    """Record one model-issued tool request on the episode lab."""
    count = request_count(lab) + 1
    lab._execution_tool_requests = count
    return count


class InfrastructureError(RuntimeError):
    """The environment could not provide the requested experiment."""


def atomic_json(path: Path, value, *, default=None) -> None:
    if path.name in {"result.json", "full_result.json"} and path.exists():
        previous = json.loads(path.read_text(encoding="utf-8"))
        prior_result = previous.get("result") if path.name == "full_result.json" else previous
        next_result = value.get("result") if path.name == "full_result.json" else value
        if prior_result is not None:
            if next_result is None or any(prior_result.get(key) != next_result.get(key)
                                          for key in ("evaluator_sha256", "seed")):
                raise FileExistsError("Refusing to replace a score with a different evaluator or seed")
    payload=json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2,default=default)+'\n'
    atomic_bytes(path,payload.encode('utf8'))


def missing_artifacts(output_dir: Path, required: tuple[str, ...]) -> list[str]:
    root = output_dir.resolve()
    missing = []
    for name in required:
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError("artifact path escaped run root")
        if not path.is_file() or path.stat().st_size == 0 and path.suffix != ".jsonl":
            missing.append(name)
    return missing
