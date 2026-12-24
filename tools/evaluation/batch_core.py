"""Shared batch reliability core: attempt-* directories, resume, retries, and summary."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

DEFAULT_RETRYABLE_FAILURE_CLASSES = ("transient_transport", "service_crash", "image_transport")
TERMINAL_STATUSES = frozenset({"passed", "failed", "invalid"})
INFRA_STATUSES = frozenset({"infra_error", "client_error", "missing_result"})


def write_json_atomic(path: Path, value: Any) -> None:
    """Write JSON atomically via fsync + unique temp file + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="." + path.name + "-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
        if os.name == "posix":
            directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def has_terminal_result(row: dict[str, Any]) -> bool:
    return row.get("status") in TERMINAL_STATUSES


def is_retryable_episode(
    row: dict[str, Any],
    retryable_classes: tuple[str, ...] | list[str] = DEFAULT_RETRYABLE_FAILURE_CLASSES,
) -> bool:
    return row.get("status") == "infra_error" and row.get("failure_class") in retryable_classes


def prepare_task_attempts(
    task_dir: Path,
    *,
    resume: bool,
    max_attempts: int,
    retryable_classes: tuple[str, ...] | list[str] = DEFAULT_RETRYABLE_FAILURE_CLASSES,
    legacy_copy_files: tuple[str, ...] = ("summary.json", "events.json", "result.json"),
    validate_attempt: Callable[[Path, dict[str, Any], bool], None] | None = None,
) -> tuple[dict[str, Any] | None, int, Path | None]:
    """Inspect attempt-* history for one task and decide whether to skip or resume.

    Returns ``(completed_row_or_None, attempt_number, pending_attempt_dir_or_None)``.
    """
    summary_path = task_dir / "summary.json"
    if resume and summary_path.exists() and not list(task_dir.glob("attempt-*")):
        legacy = task_dir / "attempt-000001"
        legacy.mkdir()
        for name in legacy_copy_files:
            if (task_dir / name).exists():
                shutil.copy2(task_dir / name, legacy / name)

    attempts = sorted(task_dir.glob("attempt-*"))
    expected_names = [f"attempt-{i:06d}" for i in range(1, len(attempts) + 1)]
    if [p.name for p in attempts] != expected_names:
        raise RuntimeError("Attempt history is not contiguous")

    for attempt in attempts:
        if not (attempt / "summary.json").exists():
            if attempt != attempts[-1]:
                raise RuntimeError("Nonterminal attempt before later episode")
            continue
        row = json.loads((attempt / "summary.json").read_text(encoding="utf-8"))
        if validate_attempt is not None:
            validate_attempt(attempt, row, attempt != attempts[-1])
        if attempt != attempts[-1] and not is_retryable_episode(row, retryable_classes):
            raise RuntimeError("Illegal retry after terminal scientific outcome")

    if attempts and (attempts[-1] / "summary.json").exists():
        latest = json.loads((attempts[-1] / "summary.json").read_text(encoding="utf-8"))
        write_json_atomic(summary_path, latest)
        if has_terminal_result(latest) or not is_retryable_episode(latest, retryable_classes):
            return latest, len(attempts), None

    number = len(attempts)
    pending = attempts[-1] if attempts and not (attempts[-1] / "summary.json").exists() else None
    if number >= max_attempts and pending is None:
        if not summary_path.exists():
            raise RuntimeError(f"Attempt history incomplete for {task_dir.name}")
        return json.loads(summary_path.read_text(encoding="utf-8")), number, None

    return None, number, pending


def run_task_attempts(
    task_dir: Path,
    *,
    resume: bool,
    max_attempts: int,
    retry_delay: float,
    retryable_classes: tuple[str, ...] | list[str] = DEFAULT_RETRYABLE_FAILURE_CLASSES,
    validate_attempt: Callable[[Path, dict[str, Any], bool], None] | None = None,
    execute_attempt: Callable[[int, Path], dict[str, Any]],
    on_retry: Callable[[int, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Run or resume the attempt-* retry loop for one task."""
    task_dir.mkdir(parents=True, exist_ok=True)
    completed, number, pending = prepare_task_attempts(
        task_dir,
        resume=resume,
        max_attempts=max_attempts,
        retryable_classes=retryable_classes,
        validate_attempt=validate_attempt,
    )
    if completed is not None:
        return completed

    summary_path = task_dir / "summary.json"
    while True:
        if pending is not None:
            attempt_dir, pending = pending, None
        else:
            number += 1
            attempt_dir = task_dir / f"attempt-{number:06d}"
            attempt_dir.mkdir()
        row = execute_attempt(number, attempt_dir)
        write_json_atomic(attempt_dir / "summary.json", row)
        write_json_atomic(summary_path, row)
        if (
            has_terminal_result(row)
            or not is_retryable_episode(row, retryable_classes)
            or number >= max_attempts
        ):
            return row
        if on_retry is not None:
            on_retry(number, row)
        time.sleep(retry_delay)


def summarize_batch_status(
    rows: list[dict[str, Any]],
    *,
    expected_count: int,
    paused_for_process_health: bool = False,
) -> dict[str, Any]:
    """Compute canonical batch counts, batch_status, and exit_code (0 or 2)."""
    passed = sum(row.get("passed") is True and row.get("valid") is True for row in rows)
    valid_count = sum(row.get("valid") is True for row in rows)
    failed_count = sum(row.get("status") == "failed" for row in rows)
    invalid_count = sum(row.get("status") == "invalid" for row in rows)
    infra_count = sum(row.get("status") in INFRA_STATUSES for row in rows)
    completed = all(row.get("status") in TERMINAL_STATUSES for row in rows)
    if paused_for_process_health:
        batch_status = "paused_for_process_health"
    elif len(rows) == expected_count and completed and infra_count == 0:
        batch_status = "complete"
    else:
        batch_status = "invalid"
    return {
        "task_count": len(rows),
        "valid_count": valid_count,
        "passed_count": passed,
        "failed_count": failed_count,
        "invalid_count": invalid_count,
        "infra_error_count": infra_count,
        "completed": completed,
        "batch_status": batch_status,
        "exit_code": 0 if batch_status == "complete" else 2,
    }


__all__ = [
    "DEFAULT_RETRYABLE_FAILURE_CLASSES",
    "INFRA_STATUSES",
    "TERMINAL_STATUSES",
    "has_terminal_result",
    "is_retryable_episode",
    "prepare_task_attempts",
    "run_task_attempts",
    "summarize_batch_status",
    "write_json_atomic",
]
