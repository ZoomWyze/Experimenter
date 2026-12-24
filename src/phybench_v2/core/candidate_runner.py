"""Host broker for v2. Use the existing trusted Landlock/seccomp worker before import."""
from __future__ import annotations

import inspect
import json
import math
import os
import selectors
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Mapping

from .isolation import project_public_payload
from .state import LabKernel, MAX_TOOL_REQUESTS

_MAX_LINE_BYTES = 4 * 1024 * 1024
_RUNTIME = Path(__file__).resolve().parents[2] / "phybench" / "robot_free"
_WORKER_FILES = ("candidate_worker.py", "candidate_sandbox.py")
_PRIVATE = {"truth", "physics_truth", "true_pair", "true_ph_of_beaker", "submit_and_grade",
            "evaluate_submission", "voltage", "source_gain", "is_healthy_terminal", "refractive_index",
            "snapshot_state", "state_digest", "scene_state", "export_episode", "reference_readings"}
_MODE = "v2-landlock-seccomp"


class _Stop(Exception):
    pass


def _invalid(_value):
    raise ValueError("invalid JSON number")


def _number(value):
    v = float(value)
    if not math.isfinite(v):
        return _invalid(value)
    return v


def _unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate field")
    return obj


def _decode(line):
    try:
        msg = json.loads(line.decode("utf-8"), parse_constant=_invalid,
                         parse_float=_number, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise _Stop("invalid protocol") from None
    if type(msg) is not dict:
        raise _Stop("invalid protocol")
    return msg


def _tools(mapping):
    allowed = dict(mapping)
    for name, fn in allowed.items():
        target = getattr(fn, "__name__", "")
        if (type(name) is not str or not name.isidentifier() or name.startswith("_")
                or name in _PRIVATE or not callable(fn) or target in _PRIVATE
                or (target.startswith("_") and target != "__call__")):
            raise ValueError("invalid public tool mapping")
    return allowed


def _dispatch(allowed, req):
    if set(req) != {"type", "name", "args", "kwargs"}:
        return {"success": False, "error": "invalid request"}
    name, args, kwargs = req["name"], req["args"], req["kwargs"]
    if type(name) is not str or name not in allowed:
        return {"success": False, "error": "tool not allowed"}
    if type(args) is not list or type(kwargs) is not dict:
        return {"success": False, "error": "invalid request"}
    try:
        inspect.signature(allowed[name]).bind(*args, **kwargs)
    except (ValueError, TypeError):
        return {"success": False, "error": "invalid arguments"}
    try:
        result = allowed[name](*args, **kwargs)
        if not isinstance(result, dict) or result.get("success") is not True:
            return {"success": False, "error": "tool request failed"}
        # Never relay a raw host error, evaluator result, or state snapshot.
        return project_public_payload(result, frozenset({
            "success", "result", "event_sequence", "acquisition_index"
        }))
    except Exception:
        raise _Stop("host tool failed") from None


def _wait(selector, deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0 or not selector.select(remaining):
        raise _Stop("candidate timed out")


def _send(pipe, obj, deadline):
    data = json.dumps(obj, allow_nan=False).encode("utf-8") + b"\n"
    if len(data) > _MAX_LINE_BYTES:
        raise _Stop("tool response too large")
    with selectors.DefaultSelector() as writable:
        writable.register(pipe, selectors.EVENT_WRITE)
        view = memoryview(data)
        while view:
            _wait(writable, deadline)
            try:
                view = view[os.write(pipe.fileno(), view):]
            except BlockingIOError:
                continue


def _messages(pipe, deadline):
    pending = bytearray()
    with selectors.DefaultSelector() as reader:
        reader.register(pipe, selectors.EVENT_READ)
        while True:
            _wait(reader, deadline)
            chunk = os.read(pipe.fileno(), 65536)
            if not chunk:
                raise _Stop("worker exited")
            pending.extend(chunk)
            while b"\n" in pending:
                line, _, pending = pending.partition(b"\n")
                if len(line) >= _MAX_LINE_BYTES:
                    raise _Stop("candidate message too large")
                yield _decode(line)
            if len(pending) >= _MAX_LINE_BYTES:
                raise _Stop("candidate message too large")


def run_isolated_candidate(
    candidate_source: str, *, tools: Mapping[str, Callable[..., Any]],
    max_calls: int = MAX_TOOL_REQUESTS, timeout_s: float = 15.0,
    audit_trace: list | None = None,
) -> dict[str, Any]:
    """Run a candidate through the kernel boundary. A returned value is not a grade."""
    if type(max_calls) is not int or not 1 <= max_calls <= MAX_TOOL_REQUESTS:
        raise ValueError("invalid call budget")
    if type(timeout_s) not in (int, float) or not math.isfinite(timeout_s) or timeout_s <= 0:
        raise ValueError("invalid timeout")
    allowed = _tools(tools)
    kernels = {getattr(getattr(fn, "__self__", None), "kernel", None) for fn in allowed.values()}
    kernels.discard(None)
    if len(kernels) > 1:
        raise ValueError("mixed episodes")
    kernel = next(iter(kernels), None)
    if kernel is not None and not isinstance(kernel, LabKernel):
        raise ValueError("invalid lab kernel")
    if kernel is not None:
        max_calls = min(max_calls, kernel.max_requests - kernel.tool_step)
    calls = rejected = 0
    ready = False

    def finish(error=None, value=None):
        return {"ok": error is None and ready, "error": error, "result": value, "calls": calls,
                "rejected": rejected, "budget_compliant": calls <= max_calls,
                "execution_mode": _MODE if ready else "isolation-unavailable",
                "isolation_ready": ready}

    if sys.platform != "linux":
        return finish("isolation unavailable")
    source = candidate_source.encode("utf-8")
    if len(source) > _MAX_LINE_BYTES:
        raise ValueError("candidate source too large")
    try:
        with tempfile.TemporaryDirectory(prefix="v2-cand-") as td:
            workspace = Path(td)
            for filename in _WORKER_FILES:
                (workspace / filename).write_bytes((_RUNTIME / filename).read_bytes())
            (workspace / "solution.py").write_bytes(source)
            # No optional packages are needed by the v2 prototype policies.
            proc = subprocess.Popen(
                [sys.executable, "-I", "-S", str(workspace / "candidate_worker.py"), "[]"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                cwd=td, env={"LANG": "C.UTF-8"}, close_fds=True, start_new_session=True)
            try:
                deadline = time.monotonic() + timeout_s
                os.set_blocking(proc.stdin.fileno(), False)
                for req in _messages(proc.stdout, deadline):
                    if not ready:
                        if req != {"type": "ready"}:
                            return finish("isolation unavailable")
                        ready = True
                        continue
                    if req.get("type") == "return" and set(req) == {"type", "value"}:
                        return finish(value=req["value"])
                    if req.get("type") != "call":
                        return finish("candidate failed")
                    calls += 1
                    if calls > max_calls:
                        rejected += 1
                        return finish("request budget exceeded")
                    before = kernel.tool_step if kernel is not None else None
                    if calls == max_calls and "submit" in allowed and req.get("name") != "submit":
                        response = {"success": False, "error": "final request reserved for submit"}
                    else:
                        response = _dispatch(allowed, req)
                    if not response["success"]:
                        rejected += 1
                    if kernel is not None and kernel.tool_step == before:
                        # Count invalid requests and read-only helpers exactly once.
                        def record(_state):
                            if not response["success"]:
                                raise ValueError("rejected request")
                            return {}
                        kernel.run_action("candidate_request", record)
                    _send(proc.stdin, response, deadline)
                    if audit_trace is not None:
                        audit_trace.append({"request": req, "response": response})
            finally:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                proc.stdin.close()
                proc.stdout.close()
    except (_Stop, OSError, ValueError, RecursionError) as exc:
        if not ready:
            return finish("isolation unavailable")
        return finish(str(exc) if isinstance(exc, _Stop) else "worker communication failed")
    return finish("worker exited")
