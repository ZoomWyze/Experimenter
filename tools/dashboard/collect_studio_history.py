#!/usr/bin/env python3
"""Summarize finished Agent Studio sessions into one reviewable JSON file.

Every studio session writes ``result.json`` (scores and hidden truth) and
``full_result.json`` (hypotheses and the full tool transcript).  This tool
collects them into a compact record: one row per submitted session plus the
tool trajectory of a few representative sessions per task.

    python3 tools/dashboard/collect_studio_history.py \
        --runs ~/phybench/runs/studio --out history.json
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SESSION_NAME = re.compile(r"^(?P<stamp>\d{8}-\d{6})-(?P<task>[a-z_]+)(?:-(?P<difficulty>l[123]))?-")
COMPACT_VALUE_CHARS = 60


def _stamp(name: str) -> str | None:
    match = SESSION_NAME.match(name)
    if not match:
        return None
    try:
        parsed = datetime.strptime(match.group("stamp"), "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return parsed.isoformat()


def _compact(value: Any) -> Any:
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    if isinstance(value, str):
        return value if len(value) <= COMPACT_VALUE_CHARS else value[:COMPACT_VALUE_CHARS] + "…"
    if isinstance(value, list):
        return f"[{len(value)} items]"
    if isinstance(value, dict):
        return {key: _compact(item) for key, item in list(value.items())[:4]}
    return str(type(value).__name__)


def trajectory(episode: dict[str, Any]) -> list[dict[str, Any]]:
    """Pair every recorded tool call with the success of its result."""

    rows: list[dict[str, Any]] = []
    pending: dict[str, Any] | None = None
    for entry in episode.get("transcript") or []:
        if entry.get("type") == "tool_call":
            pending = {
                "name": entry.get("name"),
                "arguments": {
                    key: _compact(value)
                    for key, value in (entry.get("arguments") or {}).items()
                    if key not in {"decision_summary", "measurements", "reasoning"}
                },
            }
            rows.append(pending)
        elif entry.get("type") == "tool_result" and pending is not None:
            pending["success"] = bool(entry.get("success"))
            pending["message"] = _compact(entry.get("message"))
            pending = None
    return rows


def collect(runs: Path, *, detail_per_task: int = 2) -> dict[str, Any]:
    sessions: list[dict[str, Any]] = []
    episodes: dict[str, dict[str, Any]] = {}
    for result_path in sorted(runs.glob("*/result.json")):
        directory = result_path.parent
        try:
            result = json.loads(result_path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        episode: dict[str, Any] = {}
        episode_path = directory / "full_result.json"
        if episode_path.is_file():
            try:
                episode = json.loads(episode_path.read_text())
            except (OSError, json.JSONDecodeError):
                episode = {}
        calls = trajectory(episode)
        row = {
            "session": directory.name,
            "task": result.get("task") or episode.get("task"),
            "difficulty": result.get("difficulty"),
            "version": result.get("version"),
            "model": result.get("model") or episode.get("model"),
            "score": result.get("score"),
            "passed": bool(result.get("passed")),
            "components": result.get("score_components") or {},
            "hard_gates": [
                {"id": gate.get("id"), "kind": gate.get("kind"), "name": gate.get("name"), "passed": bool(gate.get("passed"))}
                for gate in result.get("hard_gates") or []
            ],
            "tool_calls": result.get("tool_call_count") or len(calls),
            "hypotheses": len(episode.get("hypotheses") or []),
            "frames": len(list((directory / "frames").glob("*.png"))),
            "started_at": _stamp(directory.name),
            "measurement_source": result.get("measurement_source"),
        }
        sessions.append(row)
        episodes[directory.name] = {"calls": calls, "hypotheses": episode.get("hypotheses") or []}

    scored = [row for row in sessions if isinstance(row.get("score"), (int, float))]
    selected: list[str] = []
    for task in sorted({row["task"] for row in scored}):
        task_rows = sorted(
            [row for row in scored if row["task"] == task], key=lambda row: row["score"], reverse=True
        )
        for row in task_rows[:detail_per_task] + task_rows[-1:]:
            if row["session"] not in selected:
                selected.append(row["session"])
    return {
        "runs_directory": str(runs),
        "session_count": len(sessions),
        "scored_count": len(scored),
        "sessions": sessions,
        "trajectories": {name: episodes[name] for name in selected if name in episodes},
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--detail-per-task", type=int, default=2)
    args = parser.parse_args()
    report = collect(args.runs.expanduser().resolve(), detail_per_task=args.detail_per_task)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(
        f"collected {report['session_count']} sessions "
        f"({report['scored_count']} scored, {len(report['trajectories'])} trajectories) -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
