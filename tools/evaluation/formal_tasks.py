"""Authoritative selection of tasks admitted to formal evaluation."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCE = str(ROOT / "src")
if SOURCE not in sys.path:
    sys.path.insert(0, SOURCE)

from phybench.tasks import BUILTIN_TASKS

FORMAL_TASKS_PATH = ROOT / "tools/evaluation/formal_50_tasks.json"


@lru_cache(maxsize=1)
def formal_task_ids() -> tuple[str, ...]:
    data = json.loads(FORMAL_TASKS_PATH.read_text(encoding="utf-8"))
    task_ids = data.get("tasks") if isinstance(data, dict) else None
    if (not isinstance(task_ids, list) or len(task_ids) != 50
            or any(not isinstance(task_id, str) for task_id in task_ids)
            or len(task_ids) != len(set(task_ids))):
        raise ValueError(f"{FORMAL_TASKS_PATH} must contain exactly 50 unique task IDs")
    registered = set(BUILTIN_TASKS.ids())
    unknown = set(task_ids) - registered
    if unknown:
        raise ValueError(f"Formal task selection contains unregistered IDs: {sorted(unknown)}")
    return tuple(task_ids)
