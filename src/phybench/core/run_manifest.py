"""Shared run manifest and tamper-evident event journal for both tracks."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

from .execution import MAX_TOOL_REQUESTS


SCHEMA = "phybench.run-manifest.v1"
EVENT_SCHEMA = "phybench.run-event.v1"
GENESIS = "0" * 64


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def public_contract_sha256(task_id: str) -> str:
    from phybench.studio.catalog import get_task_config
    return _hash(get_task_config(task_id).public())


def _event_rows(events: Iterable[dict[str, Any]]):
    previous = GENESIS
    for sequence, original in enumerate(events, 1):
        payload = dict(original)
        kind = payload.pop("type", "event")
        body = {"schema": EVENT_SCHEMA, "sequence": sequence, "type": str(kind),
                "previous_event_hash": previous, "payload": payload}
        digest = _hash(body)
        row = {**body, "event_hash": digest}
        previous = digest
        yield row


def write_run_artifacts(
    output_dir: str | Path,
    *,
    task_id: str,
    seed: int,
    difficulty: str | None,
    track: str,
    result: dict[str, Any] | None,
    events: Iterable[dict[str, Any]],
    contract_sha256: str | None = None,
    runtime: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Create immutable, shared artifacts once an episode has a terminal record."""
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    manifest_path = root / "run_manifest.json"
    events_path = root / "run_events.jsonl"
    task = __import__("phybench.tasks", fromlist=["get_task"]).get_task(task_id)
    event_rows = list(_event_rows(events))
    event_bytes = b"".join(_canonical(row) + b"\n" for row in event_rows)
    if manifest_path.exists() or events_path.exists():
        if not manifest_path.exists() or not events_path.exists():
            raise FileExistsError("run manifest and event journal are incomplete")
        saved_manifest, _ = verify_run_artifacts(root)
        if (saved_manifest.get("task") != task_id or saved_manifest.get("seed") != int(seed)
                or saved_manifest.get("difficulty") != difficulty
                or saved_manifest.get("task_version") != task.metadata["version"]
                or saved_manifest.get("contract_sha256") != (contract_sha256 or public_contract_sha256(task_id))
                or saved_manifest.get("evaluator_sha256") != ((result or {}).get("evaluator_sha256")
                    or ((result or {}).get("evaluator") or {}).get("sha256"))
                or saved_manifest.get("track") != track
                or saved_manifest.get("event_chain_head") != (event_rows[-1]["event_hash"] if event_rows else GENESIS)
                or saved_manifest.get("result_status") != (result or {}).get("status", "missing_result")
                or saved_manifest.get("result_sha256") != _result_digest(root)):
            raise FileExistsError("existing run artifacts belong to another episode")
        return saved_manifest
    environment = {}
    evaluation = result or {}
    provenance = evaluation.get("provenance") or runtime
    if isinstance(provenance, dict):
        environment = {key: provenance.get(key) for key in
                       ("source_sha256", "assets_sha256", "release_manifest_sha256",
                        "image_digest", "python", "dependencies", "config_overrides_sha256")
                       if key in provenance}
    identity = evaluation.get("evaluator")
    task_sha = evaluation.get("task_sha256")
    evaluator_sha = evaluation.get("evaluator_sha256")
    if isinstance(identity, dict):
        task_sha = task_sha or identity.get("task_sha256")
        evaluator_sha = evaluator_sha or identity.get("sha256")
    outcome = evaluation.get("outcome") or {}
    status = evaluation.get("status", "missing_result")
    if status in {"infra_error", "infrastructure_error", "missing_result"}:
        failure_class = "infrastructure_error"
    elif status == "configuration_error":
        failure_class = "evaluator_configuration_error"
    elif status == "evaluator_error":
        failure_class = "evaluator_error"
    elif evaluation.get("valid") is True and outcome.get("budget_compliant") is False:
        failure_class = "budget_exceeded"
    elif evaluation.get("valid") is True and evaluation.get("passed") is False:
        failure_class = "scientific_failure"
    elif evaluation.get("valid") is False:
        failure_class = "invalid_submission"
    else:
        failure_class = "none"
    manifest = {
        "schema": SCHEMA,
        "run_id": root.name,
        "task": task_id,
        "task_version": task.metadata["version"],
        "task_sha256": task_sha,
        "evaluator_sha256": evaluator_sha,
        "contract_sha256": contract_sha256 or public_contract_sha256(task_id),
        "track": track,
        "seed": int(seed),
        "difficulty": difficulty,
        "request_budget": MAX_TOOL_REQUESTS,
        "environment_fingerprint": _hash(environment) if environment else None,
        "release_manifest_sha256": environment.get("release_manifest_sha256"),
        "request_contract_sha256": (provenance or {}).get("contract_sha256"),
        "tool_requests": evaluation.get("tool_requests"),
        "scientific_result_correct": outcome.get("scientific_result_correct"),
        "complete_task_success": outcome.get("complete_task_success"),
        "budget_compliant": outcome.get("budget_compliant"),
        "event_log": events_path.name,
        "event_count": len(event_rows),
        "event_chain_head": event_rows[-1]["event_hash"] if event_rows else GENESIS,
        "result_status": status,
        "failure_class": failure_class,
        "result_valid": evaluation.get("valid"),
        "result_passed": evaluation.get("passed"),
        "result_sha256": _result_digest(root),
    }
    # Exclusive creation prevents a retry from rewriting the journal of an older run.
    with events_path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(event_bytes.decode("utf-8"))
    try:
        with manifest_path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    except BaseException:
        events_path.unlink(missing_ok=True)
        raise
    return manifest


def verify_run_artifacts(run_dir: str | Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    root = Path(run_dir)
    manifest = json.loads((root / "run_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA:
        raise ValueError("Unsupported run manifest schema")
    if manifest.get("result_sha256") != _result_digest(root):
        raise ValueError("Run result does not match the immutable manifest")
    if manifest.get("event_log") != "run_events.jsonl":
        raise ValueError("Unexpected event journal path")
    path = root / "run_events.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    if len(rows) != manifest.get("event_count"):
        raise ValueError("Run event count does not match manifest")
    previous = GENESIS
    for expected_sequence, row in enumerate(rows, 1):
        digest = row.pop("event_hash", None)
        if (row.get("schema") != EVENT_SCHEMA or row.get("sequence") != expected_sequence
                or row.get("previous_event_hash") != previous or digest != _hash(row)):
            raise ValueError(f"Run event journal integrity failure at event {expected_sequence}")
        row["event_hash"] = digest
        previous = digest
    head = rows[-1]["event_hash"] if rows else GENESIS
    if head != manifest.get("event_chain_head"):
        raise ValueError("Run event chain head does not match manifest")
    return manifest, rows


def _result_digest(root: Path) -> str | None:
    path = root / "result.json"
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
