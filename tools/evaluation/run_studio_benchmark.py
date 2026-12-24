#!/usr/bin/env python3
"""Run a registered Studio benchmark at L1–L4 without operator interaction.

The Studio HTTP service owns the model call, Isaac scene, evaluator and episode
artifacts. This client only creates one benchmark session at a time, starts it
with the server-side fixed opening message, waits for its terminal event, and
writes a batch summary from the durable evaluation result.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import time
import uuid
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.evaluation.batch_core import (
    DEFAULT_RETRYABLE_FAILURE_CLASSES,
    has_terminal_result,
    is_retryable_episode,
    prepare_task_attempts,
    summarize_batch_status,
    write_json_atomic,
)
from tools.evaluation.process_health import assess as assess_process_health
from tools.evaluation.process_health import episode_metrics, summarize as summarize_process_health, validate_baseline
from tools.evaluation.formal_tasks import formal_task_ids
from tools.evaluation.run_scope import validate_output_budget, validate_run_scope

IDENTITY_SCHEMA = 'phybench.benchmark-identity.v2'


class IdentityMismatch(RuntimeError):
    """Never convert a changed experiment into a retryable episode."""


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False).encode()).hexdigest()


def task_identity(identity, task):
    return {key: identity[key] for key in ('schema','runtime','model_settings','resolved_model')} | {
        'task': task, 'task_identity': identity['tasks'][task]}


def validate_identity(identity, tasks):
    if not isinstance(identity, dict) or identity.get('schema') != IDENTITY_SCHEMA:
        raise IdentityMismatch('Studio does not provide the formal benchmark identity contract')
    if identity.get('sha256') != fingerprint({k:v for k,v in identity.items() if k!='sha256'}):
        raise IdentityMismatch('Invalid benchmark identity digest')
    if set(identity.get('tasks', {})) != set(tasks):
        raise IdentityMismatch('Benchmark identity task set differs from selected tasks')
    runtime=identity.get('runtime',{})
    if not runtime.get('source_sha256') or not runtime.get('assets_sha256') or not identity.get('resolved_model'):
        raise IdentityMismatch('Benchmark identity is missing source, assets or resolved model')
    settings=identity.get('model_settings',{})
    try:
        validate_output_budget(settings.get('max_output_tokens'),
                               visual_reader=settings.get('visual_reader_max_output_tokens', 0))
    except ValueError as exc:
        raise IdentityMismatch(str(exc)) from exc
    if (settings.get('max_output_tokens') != 8192
            or settings.get('visual_reader_max_output_tokens', 8192) != 8192):
        raise IdentityMismatch('Current formal decision and visual-reader budgets must be exactly 8192')
    sampling_keys = {'temperature','top_p'} & settings.keys()
    if (sampling_keys not in (set(), {'temperature','top_p'})
            or ('temperature' in settings and (type(settings['temperature']) not in (int,float) or not 0.0 <= settings['temperature'] <= 1.0))
            or ('top_p' in settings and (type(settings['top_p']) not in (int,float) or not 0.0 < settings['top_p'] <= 1.0))
            or 'api_seed' not in settings
            or not (settings.get('api_seed') is None or (type(settings.get('api_seed')) is int and settings['api_seed']>=0))
            or not isinstance(settings.get('model_revision'),str) or not settings['model_revision'].strip()):
        raise IdentityMismatch('Formal evaluation sampling fields must be omitted together or frozen together, with an exact model revision')
    if any(not t.get('version') or not t.get('request_contract_sha256') for t in identity['tasks'].values()):
        raise IdentityMismatch('Benchmark identity is missing task version or request contract')


RETRY_POLICY = {"version": "formal-retries-v1", "episode_attempts": 3,
                "reconnect_retries": 5, "model_format_corrections": 2,
                "retryable_failure_classes": list(DEFAULT_RETRYABLE_FAILURE_CLASSES)}


class StudioRequestError(RuntimeError):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


class ReconnectExhausted(RuntimeError):
    def __init__(self, message, events=None):
        super().__init__(message)
        self.events = events or []


class SessionGone(RuntimeError):
    def __init__(self, message, events=None):
        super().__init__(message)
        self.events = events or []


class StudioHTTP:
    def __init__(self, base_url: str, token: str, timeout: float = 30.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> tuple[int, Any]:
        url = self.base_url + path
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {
            "X-PhyBench-Studio": "1",
            "Accept": "application/json",
            "Cookie": f"phybench_studio={self.token}",
        }
        if data is not None:
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as exc:
            try:
                payload = json.load(exc)
            except Exception:
                payload = {"error": exc.read().decode("utf-8", "replace")}
            return exc.code, payload

    def catalog(self) -> dict[str, Any]:
        status, value = self.request("GET", "/api/catalog")
        if status != 200:
            raise StudioRequestError(f"catalog failed ({status}): {value}", status)
        return value

    def identity(self, tasks, difficulty, model):
        status, value = self.request('POST', '/api/benchmark-identity',
                                     {'tasks': list(tasks), 'difficulty': difficulty, 'model': model})
        if status != 200:
            raise IdentityMismatch(f'benchmark identity preflight failed ({status})')
        return value

    def create(self, task: str, seed: int, difficulty: str, model: str | None,
               benchmark_identity=None, request_id=None) -> dict[str, Any]:
        body: dict[str, Any] = {
            "task": task, "seed": seed, "difficulty": difficulty,
            "session_mode": "benchmark",
            "benchmark_identity": benchmark_identity,
        }
        if model:
            body["model"] = model
        if request_id:body['request_id']=request_id
        status, value = self.request("POST", "/api/session", body)
        if status == 410:raise SessionGone('reserved creation lost')
        if status != 201:
            raise StudioRequestError(f"session creation failed for {task} ({status}): {value}", status)
        return value

    def start(self, session_id: str) -> None:
        # Omitting message is intentional: the server injects
        # BENCHMARK_USER_MESSAGE and rejects all custom openings.
        status, value = self.request("POST", "/api/chat", {"session_id": session_id})
        if status != 202:
            raise StudioRequestError(f"episode start failed ({status}): {value}", status)

    def events(self, session_id: str, after: int) -> dict[str, Any]:
        status, value = self.request("GET", f"/api/events?session_id={session_id}&after={after}")
        if status == 404:
            raise SessionGone(session_id)
        if status != 200:
            raise StudioRequestError(f"event polling failed ({status}): {value}", status)
        return value

    def evaluation(self, session_id: str) -> dict[str, Any] | None:
        status, value = self.request("GET", f"/api/evaluation?session_id={session_id}")
        if status == 409:
            return None
        if status != 200:
            raise StudioRequestError(f"evaluation fetch failed ({status}): {value}", status)
        return value


def terminal_event(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    for row in reversed(rows):
        if row.get("type") == "status" and row.get("terminal"):
            return row
    return None


def wait_episode(client: StudioHTTP, session_id: str, timeout: float, poll: float, reconnect_retries: int = 5, audit=None) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    failures = 0
    after = 0
    all_events = []
    last_report = time.monotonic()
    while True:
        try:
            payload = client.events(session_id, after)
            rows = payload.get("events") or []
            all_events.extend(rows)
            if rows:
                after = max(int(row.get("seq", after)) for row in rows)
            if terminal_event(all_events) and not payload.get("busy", True):
                return all_events, client.evaluation(session_id)
            failures = 0
            if time.monotonic() - last_report >= timeout:
                print(f"    session={session_id}, events={after}, busy={payload.get('busy')}; waiting", flush=True)
                last_report = time.monotonic()
        except SessionGone:
            # The process may have died AFTER committing the scientific result.
            # A durable outcome takes precedence over creating another attempt.
            try:result=client.evaluation(session_id)
            except StudioRequestError as exc:
                if exc.status!=404:raise ReconnectExhausted('Durable result recovery uncertain',all_events) from exc
                result=None
            except OSError as exc:
                raise ReconnectExhausted('Durable result recovery uncertain',all_events) from exc
            if result is not None:return all_events,result
            raise SessionGone(session_id, all_events)
        except (OSError, RuntimeError, ValueError) as exc:
            failures += 1
            if audit is not None:
                audit.append({"operation": "poll", "session_id": session_id,
                              "retry": failures, "error_type": type(exc).__name__})
            if not retryable_client_error(exc) or failures > reconnect_retries:
                raise ReconnectExhausted("Cannot confirm episode state; resume the SAME session", all_events) from exc
            print(f"    reconnecting to {session_id}: {exc}", flush=True)
        time.sleep(poll)


def compact_row(task: str, session: dict[str, Any], result: dict[str, Any] | None,
                events: list[dict[str, Any]], error: str | None = None) -> dict[str, Any]:
    result = result or {}
    details = result.get("details") or {}
    outcome = result.get('outcome') or {}
    def scientific_bool(name):
        value = outcome.get(name, result.get(name))
        return value if type(value) is bool else None
    def observation_review_bool():
        value = scientific_bool('observation_review_correct')
        if value is not None:
            return value
        for check in outcome.get('checks') or ():
            if isinstance(check, dict) and check.get('id') == 'measurement_diagnosis':
                passed = check.get('passed')
                return passed if type(passed) is bool else None
        return None
    return {
        "task": task,
        "session_id": session.get("session_id"),
        "seed": session.get("seed"),
        "difficulty": session.get("difficulty"),
        "model": session.get("model"),
        "session_mode": session.get("session_mode"),
        "status": result.get("status", "client_error" if error else "missing_result"),
        "valid": result.get("valid", False),
        "passed": result.get("passed", False),
        "score": result.get("score"),
        "scientific_result_correct": scientific_bool('scientific_result_correct'),
        "complete_task_success": scientific_bool('complete_task_success'),
        "observation_review_correct": observation_review_bool(),
        "budget_compliant": scientific_bool('budget_compliant'),
        "version": result.get('version'),
        "evaluation_protocol": result.get('evaluation_protocol'),
        "evaluator_sha256": result.get('evaluator_sha256'),
        "benchmark_identity": result.get('benchmark_identity', session.get('benchmark_identity')),
        "tool_call_count": details.get("tool_call_count"),
        "hypothesis_count": details.get("hypothesis_count"),
        "score_components": result.get("score_components", {}),
        "score_weights": result.get("score_weights", {}),
        "hard_gates": result.get("hard_gates", []),
        "failed_gates": result.get("failed_gates", []),
        "reason": result.get("reason") or error,
        "event_count": len(events),
        "termination_reason": result.get("termination_reason"),
        "failure_class": result.get("failure_class"),
        "tool_requests": result.get("tool_requests"),
        "visual_retry_policy": result.get("visual_retry_policy"),
        "model_request_count": sum(e.get("type") == "model_request" for e in events),
        "model_usage": result.get("model_usage"),
        "format_correction_count": sum(e.get("type") == "visual_batch_retry" and e.get("reason") == "invalid_format" for e in events),
        "transport_retry_count": sum(e.get("type") in {"visual_batch_retry", "model_transport_retry"} and e.get("reason") == "transient_transport" for e in events),
        "review_tool_call_count": sum(e.get("type") == "tool_call" and e.get("name") == "review_visual_frames" for e in events),
    }


def write_json(path, value):
    write_json_atomic(path, value)


def create_session(client, attempt_dir, task, seed, difficulty, model, identity, retries, delay, audit):
    path=attempt_dir/'create-request.json'
    if path.exists():request_id=json.loads(path.read_text(encoding='utf8'))['request_id']
    else:
        request_id=uuid.uuid4().hex
        write_json(path,dict(request_id=request_id))
    for index in range(retries+1):
        try:
            return client.create(task,seed,difficulty,model,benchmark_identity=identity,request_id=request_id)
        except SessionGone:raise
        except (OSError,RuntimeError,ValueError) as exc:
            if not retryable_client_error(exc):raise
            audit.append(dict(operation='create',request_id=request_id,retry=index,error_type=type(exc).__name__))
            if index==retries:
                raise ReconnectExhausted('Creation response uncertain; resume the SAME request_id') from exc
            time.sleep(delay)


def has_result(row):
    return has_terminal_result(row)


def retryable_client_error(exc):
    if isinstance(exc, StudioRequestError):
        return exc.status in {408, 429, 500, 502, 503, 504}
    return isinstance(exc, OSError)


def retryable_episode(row):
    return is_retryable_episode(row, RETRY_POLICY["retryable_failure_classes"])


def run(args: argparse.Namespace) -> int:
    development = bool(getattr(args, "development", False))
    validate_run_scope(args.seed, development=development, anchor_probe=args.anchor_probe,
                       task_ids=getattr(args, 'task', None))
    if min(args.retry_delay, args.poll, args.episode_timeout) <= 0 or args.max_attempts < 1 or args.reconnect_retries < 0:
        raise ValueError("Delays must be positive; max-attempts must be positive (unlimited retries are forbidden)")
    policy = {**RETRY_POLICY, "episode_attempts": args.max_attempts,
              "reconnect_retries": args.reconnect_retries, "retry_delay": args.retry_delay,
              "poll": args.poll, "http_timeout": args.http_timeout}
    token = args.token or os.environ.get("PHYBENCH_STUDIO_ACCESS_TOKEN", "")
    if not token:
        raise SystemExit("Set PHYBENCH_STUDIO_ACCESS_TOKEN or pass --token.")
    client = StudioHTTP(args.base_url, token, timeout=args.http_timeout)
    catalog = client.catalog()
    if catalog.get("session_creation_protocol") != "durable-idempotent-v1":
        raise RuntimeError("Server does not support durable idempotent session creation")
    requested = getattr(args, 'task', None)
    selected_tasks_list = list(dict.fromkeys(requested or formal_task_ids()))
    if getattr(args, "shuffle", False):
        random.Random(args.seed).shuffle(selected_tasks_list)
    selected_tasks = tuple(selected_tasks_list)
    if not selected_tasks:
        raise RuntimeError('No tasks selected for evaluation')
    if catalog.get("retry_policy_version") != RETRY_POLICY["version"]:
        raise RuntimeError("Studio retry policy is missing or incompatible; update server before formal evaluation")
    policy["server_visual_policy"] = catalog.get("visual_retry_policy")
    expected_message = catalog.get("benchmark_user_message")
    if not expected_message:
        raise RuntimeError("Studio catalog did not publish benchmark_user_message")
    catalog_tasks = {row.get("id") or row.get("task") for row in catalog.get("tasks", [])}
    missing = [task for task in selected_tasks if task not in catalog_tasks]
    if missing:
        raise RuntimeError("Studio catalog is missing tasks: " + ", ".join(missing))
    identity = client.identity(selected_tasks, args.difficulty, args.model)
    validate_identity(identity, selected_tasks)
    resolved_model = identity['resolved_model']
    runner_sha256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    process_baseline = None
    process_baseline_sha256 = None
    if bool(args.process_baseline) == bool(args.anchor_probe):
        raise RuntimeError("Run either a gated anchor probe or a full batch with --process-baseline")
    if args.anchor_probe and len(selected_tasks) != 1:
        raise RuntimeError("Each --anchor-probe invocation must contain exactly one episode")
    if args.process_baseline:
        baseline_path = Path(args.process_baseline)
        process_baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        if not isinstance(process_baseline, dict) or not process_baseline.get("probe_passed"):
            raise RuntimeError("Process-health baseline is missing or its anchor probe did not pass")
        validate_baseline(process_baseline)
        process_baseline_sha256 = hashlib.sha256(baseline_path.read_bytes()).hexdigest()

    output = Path(args.output).resolve()
    if args.resume:
        saved = json.loads((output / "batch-config.json").read_text(encoding="utf-8"))
        for key, value in {"tasks": list(selected_tasks), "seed": args.seed, "difficulty": args.difficulty, "model": args.model,
                           "base_url": args.base_url, "benchmark_user_message": expected_message, "retry_policy": policy,
                           "benchmark_identity": identity, "runner_sha256": runner_sha256,
                           "process_baseline_sha256": process_baseline_sha256,
                           "purpose": "development" if development else "formal",
                           "phase": "anchor_probe" if args.anchor_probe else "benchmark"}.items():
            if saved.get(key) != value:
                raise RuntimeError(f"Resume configuration mismatch: {key}")
    else:
        output.mkdir(parents=True, exist_ok=False)
        (output / "batch-config.json").write_text(json.dumps({
            "schema": ("ai4s-experimenter.development-benchmark.v1" if development
                       else "ai4s-experimenter.formal-benchmark.v3"),
            "purpose": "development" if development else "formal",
            "tasks": selected_tasks, "retry_policy": policy,
            "difficulty": args.difficulty, "seed": args.seed, "model": args.model,
            "session_mode": "benchmark", "benchmark_user_message": expected_message,
            "base_url": args.base_url, "started_at": datetime.now(timezone.utc).isoformat(),
            "benchmark_identity": identity, "resolved_model": resolved_model,
            "runner_sha256": runner_sha256,
            "process_baseline_sha256": process_baseline_sha256,
            "phase": "anchor_probe" if args.anchor_probe else "benchmark",
        }, indent=2), encoding="utf-8")

    if args.resume:
        # Preserve old aggregate reports and legacy attempts before replacing them.
        archive = output / ("before-resume-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%f"))
        archive.mkdir()
        for name in ("summary.json", "summary.md"):
            if (output / name).exists():
                shutil.copy2(output / name, archive / name)
    rows = []
    health_rows = []
    guard_alert = None

    def save_process_health(alert):
        write_json(output / "process-health.json", {
            "schema": "phybench.process-health.v1", "status": alert["status"],
            "alerts": alert["alerts"], "metrics": alert["metrics"],
            "probe_baseline": process_baseline, "episodes": health_rows,
        })
        if alert["status"] == "pause_and_alert":
            write_json(output / "guard-alert.json", {
                "schema": "phybench.process-health-alert.v1",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "action": "paused_before_next_episode", **alert,
            })

    recycle_every = int(getattr(args, "recycle_every", 0) or 0)
    recycle_command = str(getattr(args, "recycle_command", "") or "").strip()
    if recycle_every < 0:
        raise ValueError("--recycle-every must be non-negative")
    recycled_after_tasks: list[str] = []

    for index, task in enumerate(selected_tasks, 1):
        if guard_alert and guard_alert["status"] == "pause_and_alert":
            break
        task_dir = output / task
        task_dir.mkdir(exist_ok=True)
        summary_path = task_dir / "summary.json"
        if args.resume and summary_path.exists():
            saved = json.loads(summary_path.read_text(encoding="utf-8"))
            if saved.get('benchmark_identity') != task_identity(identity, task):
                raise IdentityMismatch(f'Resume summary identity mismatch: {task}')

        def validate_studio_attempt(attempt: Path, row: dict[str, Any], _is_prior: bool) -> None:
            if row.get('benchmark_identity') != task_identity(identity, task):
                raise IdentityMismatch('Attempt identity mismatch')
            result_file = attempt / 'result.json'
            if not result_file.exists():
                raise RuntimeError('Attempt summary has no durable result artifact')
            durable = json.loads(result_file.read_text(encoding='utf8'))
            if durable is not None:
                if durable.get('benchmark_identity') != task_identity(identity, task):
                    raise IdentityMismatch('Durable result identity mismatch')
                for key in ('status', 'valid', 'passed'):
                    if row.get(key) != durable.get(key):
                        raise RuntimeError('Attempt summary differs from durable result')
            elif row.get('status') != 'infra_error':
                raise RuntimeError('Scientific outcome missing durable result')

        completed_row, number, pending = prepare_task_attempts(
            task_dir,
            resume=args.resume,
            max_attempts=args.max_attempts,
            retryable_classes=RETRY_POLICY["retryable_failure_classes"],
            validate_attempt=validate_studio_attempt,
        )
        if completed_row is not None:
            rows.append(completed_row)
            if process_baseline is not None and completed_row.get("process_metrics"):
                health_rows.append(completed_row["process_metrics"])
                guard_alert = assess_process_health(health_rows, process_baseline)
                save_process_health(guard_alert)
            continue
        while True:
            if pending:
                attempt_dir, pending = pending, None
            else:
                number += 1
                attempt_dir = task_dir / f"attempt-{number:06d}"
                attempt_dir.mkdir()
            print(f"[{index}/{len(selected_tasks)}] {task}: attempt {number}", flush=True)
            session, events, result, error = {}, [], None, None
            retry_audit = []
            caught = None
            try:
                session_path = attempt_dir / "session.json"
                if session_path.exists():
                    session = json.loads(session_path.read_text(encoding="utf-8"))
                else:
                    current = client.identity(selected_tasks, args.difficulty, resolved_model)
                    if current != identity:
                        raise IdentityMismatch('Benchmark identity changed during batch')
                    session = create_session(client,attempt_dir,task,args.seed,args.difficulty,resolved_model,
                        task_identity(identity,task),args.reconnect_retries,args.retry_delay,retry_audit)
                    write_json(session_path, session)
                if session.get('benchmark_identity') != task_identity(identity, task):
                    raise IdentityMismatch(f'Session identity mismatch: {task}')
                if session.get("session_mode") != "benchmark":
                    raise RuntimeError("server returned a non-benchmark session")
                # Reconnect after uncertain POST responses; never duplicate an active episode.
                saved_result = attempt_dir / "result.json"
                if saved_result.exists():
                    result = json.loads(saved_result.read_text(encoding="utf8"))
                    saved_events = attempt_dir / "events.json"
                    if saved_events.exists():
                        events = json.loads(saved_events.read_text(encoding="utf8"))
                start_failures = 0
                while result is None:
                    try:
                        state = client.events(session["session_id"], 0)
                        if state.get("benchmark_started") or terminal_event(state.get("events") or []):
                            break
                        client.start(session["session_id"])
                        break
                    except SessionGone:
                        try:
                            result = client.evaluation(session["session_id"])
                        except StudioRequestError as exc:
                            if exc.status == 404:
                                raise SessionGone(session["session_id"]) from exc
                            raise ReconnectExhausted("Committed result recovery uncertain") from exc
                        except (OSError, RuntimeError, ValueError) as exc:
                            raise ReconnectExhausted("Committed result recovery uncertain") from exc
                        if result is None:
                            raise
                        break
                    except (OSError, RuntimeError, ValueError) as exc:
                        start_failures += 1
                        retry_audit.append({"operation": "start", "retry": start_failures, "error_type": type(exc).__name__})
                        if not retryable_client_error(exc) or start_failures > args.reconnect_retries:
                            raise ReconnectExhausted("Start state uncertain; resume the SAME session") from exc
                        print(f"    waiting to start: {exc}", flush=True)
                        time.sleep(args.retry_delay)
                print(f"    running session={session['session_id']}", flush=True)
                if result is None:
                    events, result = wait_episode(client, session["session_id"], args.episode_timeout, args.poll, args.reconnect_retries, retry_audit)
                if result is not None and result.get('benchmark_identity') != task_identity(identity, task):
                    raise IdentityMismatch(f'Result identity mismatch: {task}')
                if result is None:
                    error = "Session lost or terminal evaluation missing"
            except IdentityMismatch:
                raise
            except (OSError, RuntimeError, ValueError) as exc:
                caught = exc
                error = f"{type(exc).__name__}: {exc}"
                events = getattr(exc, "events", events)
            row = compact_row(task, session, result, events, error)
            row["process_metrics"] = episode_metrics(result, events)
            if isinstance(caught, ReconnectExhausted):
                # Keep attempt pending: a network timeout does NOT authorize another model episode.
                write_json(attempt_dir / "events.json", events)
                write_json(attempt_dir / "client-reconnect.json", {"error": error, "retries": retry_audit})
                raise caught
            if result is None:
                row["failure_class"] = ("service_crash" if isinstance(caught, SessionGone) else
                                        "transient_transport" if caught and retryable_client_error(caught) else "unclassified_environment")
                row["status"] = "infra_error"
            row["attempt_count"] = number
            row["client_retries"] = retry_audit
            row["retry_policy"] = policy
            row["event_tool_call_count"] = sum(e.get("type") == "tool_call" for e in events)
            row["errors"] = [e.get("message") for e in events if e.get("type") == "error"]
            write_json(attempt_dir / "events.json", events)
            write_json(attempt_dir / "result.json", result)
            write_json(task_dir / "events.json", events)
            from phybench.core.run_manifest import write_run_artifacts
            write_run_artifacts(attempt_dir, task_id=task, seed=args.seed, difficulty=args.difficulty,
                                track="studio-visual", result=result or row, events=events,
                                runtime={**identity["runtime"],
                                         "contract_sha256": identity["tasks"][task]["request_contract_sha256"]})
            print(f"    {row['status']} score={row['score']} calls={row['tool_call_count']}", flush=True)
            row["all_attempt_model_request_count"] = row["model_request_count"] + sum(
                json.loads(p.read_text(encoding="utf-8")).get("model_request_count", 0)
                for p in task_dir.glob("attempt-*/summary.json") if p.parent != attempt_dir)
            write_json(attempt_dir / "summary.json", row)
            write_json(summary_path, row)
            if has_result(row) or not retryable_episode(row) or number >= args.max_attempts:
                rows.append(row)
                if process_baseline is not None and has_result(row):
                    health_rows.append(row["process_metrics"])
                    guard_alert = assess_process_health(health_rows, process_baseline)
                    save_process_health(guard_alert)
                    if guard_alert["status"] == "pause_and_alert":
                        print(json.dumps({"process_health": "pause_and_alert",
                                          "alerts": guard_alert["alerts"],
                                          "episodes": guard_alert["window_episodes"]}), flush=True)
                        break
                break
            print(f"    retry in {args.retry_delay}s: {row['errors'] or row['reason']}", flush=True)
            time.sleep(args.retry_delay)
        if guard_alert and guard_alert["status"] == "pause_and_alert":
            break
        if recycle_every > 0 and index % recycle_every == 0 and index < len(selected_tasks) and recycle_command:
            print(f"[recycle] after {index} tasks ({task}): running recycle command", flush=True)
            subprocess.run(recycle_command, shell=True, check=True)
            for _ in range(30):
                try:
                    client.catalog()
                    break
                except Exception:
                    time.sleep(1.0)
            recycled_after_tasks.append(task)

    batch_stats = summarize_batch_status(
        rows,
        expected_count=len(selected_tasks),
        paused_for_process_health=bool(guard_alert and guard_alert["status"] == "pause_and_alert"),
    )
    passed = batch_stats["passed_count"]
    infra = batch_stats["infra_error_count"]
    completed = batch_stats["completed"]
    summary = {
        "schema": ("ai4s-experimenter.development-benchmark.v1" if development
                   else "ai4s-experimenter.formal-benchmark.v3"),
        "purpose": "development" if development else "formal",
        "tasks": rows, "retry_policy": policy,
        "task_count": batch_stats["task_count"], "valid_count": batch_stats["valid_count"],
        "passed_count": passed, "failed_count": batch_stats["failed_count"],
        "infra_error_count": infra,
        "batch_status": batch_stats["batch_status"],
        "model_pass_rate": passed / len(selected_tasks),
        "scientific_correct_count": sum(r.get('scientific_result_correct') is True for r in rows),
        "scientific_assessed_count": sum(type(r.get('scientific_result_correct')) is bool for r in rows),
        "complete_task_success_count": sum(r.get('complete_task_success') is True for r in rows),
        "invalid_count": batch_stats["invalid_count"],
        "benchmark_identity": identity,
        "process_health": guard_alert,
        "shuffled": bool(getattr(args, "shuffle", False)),
        "recycle_every": recycle_every,
        "recycled_after_tasks": recycled_after_tasks,
        "conclusion": (
            f"{len(selected_tasks)}/{len(selected_tasks)} valid benchmark episodes completed; model passed every {args.difficulty} experiment."
            if passed == len(selected_tasks) and infra == 0 else
            f"All experiments produced outcomes; {passed} passed. Scientific failures retained."
            if completed and infra == 0 else
            "Batch incomplete: infrastructure errors remain."
        ),
    }
    write_json(output / 'summary.json',summary)
    lines = [
        f"# Formal {args.difficulty} benchmark",
        "",
        f"Batch status: `{summary['batch_status']}`; passed `{passed}/{len(selected_tasks)}`; infrastructure errors `{infra}`.",
        "",
        "| Task | Status | Scientific correct | Complete success | Tool calls | Failed gates | Conclusion |",
        "| --- | --- | --- | --- | ---: | --- | --- |",
    ]
    for row in rows:
        gates = ", ".join(row.get("failed_gates") or []) or "-"
        conclusion = str(row.get("reason") or "-").replace("|", "/")
        lines.append(
            f"| {row['task']} | {row['status']} | {row.get('scientific_result_correct')} | "
            f"{row.get('complete_task_success')} | {row.get('tool_call_count', '-')} | {gates} | {conclusion} |"
        )
    (output / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("batch_status", "passed_count", "failed_count", "infra_error_count", "conclusion")}, ensure_ascii=False), flush=True)
    return batch_stats["exit_code"]


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base-url", default="http://127.0.0.1:8098")
    p.add_argument("--token", default="")
    p.add_argument("--task", action="append",
                   help="Repeat to select task IDs from the formal 50; default: all 50 tasks")
    p.add_argument("--model", default="", help="Optional model allowed by Studio")
    p.add_argument("--difficulty", default="L1", choices=("L1", "L2", "L3", "L4"))
    p.add_argument("--seed", type=int, default=1000)
    p.add_argument("--development", action="store_true",
                   help="Label a development run and require seed < 1000")
    p.add_argument("--output", default="runs/formal-l1")
    p.add_argument("--episode-timeout", type=float, default=60.0, help="Progress reminder interval; never abandons an active session")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--retry-delay", type=float, default=15.0)
    p.add_argument("--max-attempts", type=int, default=3, help="Fixed total episode attempts, infrastructure only; minimum 1")
    p.add_argument("--reconnect-retries", type=int, default=5)
    p.add_argument("--poll", type=float, default=2.0)
    p.add_argument("--http-timeout", type=float, default=30.0)
    p.add_argument("--process-baseline", help="Passing anchor-probe metrics JSON; enables early process-health circuit breaker")
    p.add_argument("--anchor-probe", action="store_true", help="Run an isolated probe episode before baseline creation")
    p.add_argument("--shuffle", action="store_true", help="Deterministically shuffle task order using --seed to reduce position bias")
    p.add_argument("--recycle-every", type=int, default=0, help="Run --recycle-command after every N tasks (0 = disabled)")
    p.add_argument("--recycle-command", default="", help="Optional shell command to restart/recycle renderer between chunks")
    return p


if __name__ == "__main__":
    raise SystemExit(run(parser().parse_args()))
