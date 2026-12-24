"""Load a benchmark candidate without exposing environment internals."""

from __future__ import annotations

import importlib.util
from pathlib import Path


def load_solve(path: str | Path):
    candidate = Path(path)
    if not candidate.is_file():
        raise FileNotFoundError(f"candidate does not exist: {candidate}")
    spec = importlib.util.spec_from_file_location("phybench_candidate", candidate)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import candidate: {candidate}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    solve = getattr(module, "solve", None)
    if not callable(solve):
        raise TypeError("candidate must define solve(lab)")
    return solve
