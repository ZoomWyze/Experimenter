"""Environment-side broker for sandboxed numerical candidates."""

from __future__ import annotations

import importlib.util
import inspect
import json
import math
import os
import selectors
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import time
import re
from pathlib import Path

from phybench.core.execution import MAX_TOOL_REQUESTS, record_tool_request


MAX_MESSAGE = 4 * 1024 * 1024
MAX_CALLS = MAX_TOOL_REQUESTS


_PRIVATE_HELP_KEY = re.compile(
    r"(?i)(?:result_precision|evaluation_precision|tolerances?|thresholds?|accuracy|acceptance|hard_gates?|anomal|display_defect|"
    r"measurement_assessment|affected_readings)"
)


def sanitize_public(value):
    """Remove evaluator-side acceptance details from model-visible receipts."""
    if isinstance(value, dict):
        result = {}
        for key, item in value.items():
            key_text = str(key)
            if _PRIVATE_HELP_KEY.search(key_text):
                continue
            result[key] = sanitize_public(item)
        return result
    if isinstance(value, list):
        return [sanitize_public(item) for item in value]
    if isinstance(value, str):
        # Public source contracts already contain the current policy. Preserve
        # apparatus explanations and product goals instead of rewriting prose.
        return value
    return value


class IsolationUnavailable(RuntimeError):
    """An infrastructure failure, never a model capability failure."""


class CandidateFailure(RuntimeError):
    """A candidate crashed, exceeded its budget, or broke the wire protocol."""


def _reject_constant(value):
    raise ValueError("non-finite JSON number")


def _finite_float(value):
    result = float(value)
    if not math.isfinite(result):
        raise ValueError("non-finite JSON number")
    return result


def public_tools(lab):
    # help is a read-only public contract, not a reflection over lab attributes.
    # Discover it without charging an extra tool call to the policy.
    sequence, length = lab._sequence, len(lab._transcript)
    try:
        names = lab.help()["observation"]["tools"]
    finally:
        lab._sequence = sequence
        del lab._transcript[length:]
    names = {"help", *names}
    forbidden = {"truth", "public_setup", "scene_state", "export_episode",
                 "reference_measurements", "reference_observation", "capture_request"}
    if any(not isinstance(n, str) or n.startswith("_") or n in forbidden for n in names):
        raise IsolationUnavailable("invalid public tool contract")
    return {name: getattr(lab, name) for name in names}


def dispatch(tools, request):
    failure = {"success": False, "message": "Invalid tool request", "observation": {}}
    name = request.get("name")
    args, kwargs = request.get("args"), request.get("kwargs")
    if not isinstance(name, str) or name not in tools or not isinstance(args, list) or not isinstance(kwargs, dict):
        return failure
    owner = getattr(tools[name], '__self__', None)
    # Enforce first-submission freeze at the public boundary even for legacy
    # labs whose individual methods do not yet guard a closed experiment.
    if owner is not None and getattr(owner, '_submitted_answer', None) is not None:
        return {'success': False, 'message': 'The submitted experiment is closed', 'observation': {}}
    try:
        call_kwargs = kwargs
        assessment = None
        task_id = getattr(getattr(tools[name], "__self__", None), "task_id", None)
        if name == 'submit' and task_id:
            from phybench.tasks import get_task
            from phybench.core.result_only import PROTOCOL
            from phybench.core.observation_review import submission_problem as review_problem
            if get_task(task_id).metadata.get('evaluation_protocol') == PROTOCOL:
                problem = review_problem(task_id, kwargs.get('observation_review'))
                if 'measurement_assessment' in kwargs:
                    problem = 'Use the required public observation_review field.'
                if problem:
                    from phybench.agent.protocol import ToolResult
                    owner._call('submit', kwargs)
                    return sanitize_public(owner._result('submit', ToolResult(False, problem)))
        from phybench.core.discovery_contract import enabled, REMOVED_TOOLS
        if enabled(task_id):
            if name in REMOVED_TOOLS:
                return failure
            if name == 'state_hypothesis':
                from phybench.agent.protocol import ToolResult
                if args or set(kwargs)-{'statement','prediction','decision_summary'}:
                    return failure
                statement=kwargs.get('statement')
                if not isinstance(statement,str) or not statement.strip():
                    return failure
                owner._call(name,kwargs)
                owner._hypotheses.append({'statement':statement,'prediction':str(kwargs.get('prediction',''))})
                return sanitize_public(owner._result(name,ToolResult(True,'Notebook entry recorded.',{})))
            if name == 'submit':
                if args:
                    return failure
                from phybench.core.discovery_result import submit
                return sanitize_public(submit(owner, kwargs))
        if name == "submit" and task_id and ("measurement_assessment" in kwargs or "observation_review" in kwargs):
            from phybench.core.result_only import PROTOCOL
            from phybench.tasks import get_task
            task = get_task(task_id)
            if task.metadata.get("evaluation_protocol") == PROTOCOL:
                call_kwargs = dict(kwargs)
                if 'observation_review' in call_kwargs:
                    from phybench.core.observation_review import private_report
                    review = call_kwargs.pop('observation_review')
                    if 'measurement_assessment' in call_kwargs:
                        return failure
                    call_kwargs['measurement_assessment'] = private_report(review)
                signature = inspect.signature(tools[name])
                accepts_report = ("measurement_assessment" in signature.parameters
                                  or any(p.kind == inspect.Parameter.VAR_KEYWORD
                                         for p in signature.parameters.values()))
                if not accepts_report:
                    assessment = call_kwargs.pop('measurement_assessment')
        inspect.signature(tools[name]).bind(*args, **call_kwargs)
        result = tools[name](*args, **call_kwargs)
        if assessment is not None and isinstance(result, dict) and result.get("success"):
            lab = getattr(tools[name], "__self__", None)
            submitted = getattr(lab, "_submitted_answer", None)
            if isinstance(submitted, dict):
                submitted = dict(submitted)
                submitted["measurement_assessment"] = assessment
                lab._submitted_answer = submitted
                for row in reversed(getattr(lab, "_transcript", [])):
                    if row.get("type") == "tool_call" and row.get("name") == "submit":
                        row.setdefault("arguments", {})["measurement_assessment"] = assessment
                        break
        # debug and any future evaluator-only fields never cross the boundary.
        public = {key: result[key] for key in ("success", "message", "observation")}
        public = sanitize_public(public)
        json.dumps(public, allow_nan=False)
        return public
    except Exception:
        return {"success": False, "message": "Tool request failed", "observation": {}}


def run_candidate(lab, candidate_path, *, timeout=120.0):
    if sys.platform != "linux":
        raise IsolationUnavailable("numerical candidates require Linux with Landlock and seccomp")
    tools = public_tools(lab)
    source = Path(candidate_path).read_bytes()
    if len(source) > MAX_MESSAGE:
        raise CandidateFailure("candidate source too large")
    runtime = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="candidate-") as directory:
        workspace = Path(directory)
        (workspace / "solution.py").write_bytes(source)
        for name in ("candidate_worker.py", "candidate_sandbox.py"):
            shutil.copyfile(runtime / name, workspace / name)
        # A fresh exec, never forked Python state. No PHYBENCH_*, inherited
        # credentials, PYTHONPATH, output path, seed or difficulty in argv/env.
        env = {"PATH": os.defpath, "LANG": "C.UTF-8", "OPENBLAS_NUM_THREADS": "1",
               "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
        packages = sorted({sysconfig.get_path("purelib"), sysconfig.get_path("platlib")})
        numpy_spec = importlib.util.find_spec("numpy")
        if numpy_spec and numpy_spec.origin:
            packages.append(str(Path(numpy_spec.origin).resolve().parent.parent))
        process = subprocess.Popen(
            [sys.executable, "-I", "-S", str(workspace / "candidate_worker.py"), json.dumps(packages)],
            cwd=workspace, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True,
        )
        deadline = time.monotonic() + timeout
        buffer = bytearray()
        ready = False
        calls = 0
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        os.set_blocking(process.stdin.fileno(), False)

        def reply(response):
            with selectors.DefaultSelector() as writable:
                writable.register(process.stdin, selectors.EVENT_WRITE)
                view = memoryview(response)
                while view:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not writable.select(max(0, remaining)):
                        raise CandidateFailure("candidate timed out")
                    try:
                        count = os.write(process.stdin.fileno(), view)
                    except BlockingIOError:
                        continue
                    except BrokenPipeError as exc:
                        raise CandidateFailure("candidate closed the tool channel") from exc
                    view = view[count:]

        try:
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(max(0, remaining)):
                    if not ready:
                        raise IsolationUnavailable("candidate isolation startup timed out")
                    raise CandidateFailure("candidate timed out")
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    if not ready:
                        raise IsolationUnavailable("candidate isolation could not start")
                    raise CandidateFailure("candidate exited without a result")
                buffer.extend(chunk)
                while b"\n" in buffer:
                    line, _, rest = buffer.partition(b"\n")
                    buffer = bytearray(rest)
                    if len(line) > MAX_MESSAGE:
                        raise CandidateFailure("candidate message too large")
                    try:
                        message = json.loads(line, parse_constant=_reject_constant, parse_float=_finite_float)
                    except (ValueError, RecursionError) as exc:
                        raise CandidateFailure("invalid candidate message") from exc
                    if not isinstance(message, dict):
                        raise CandidateFailure("invalid candidate message")
                    kind = message.get("type")
                    if not ready:
                        if kind != "ready":
                            raise IsolationUnavailable("candidate isolation unavailable; no unsafe fallback")
                        ready = True
                    elif kind == "call":
                        calls += 1
                        record_tool_request(lab)
                        if calls > MAX_CALLS:
                            raise CandidateFailure("candidate tool-call budget exceeded")
                        response = json.dumps(dispatch(tools, message), allow_nan=False).encode() + b"\n"
                        if len(response) > MAX_MESSAGE:
                            raise CandidateFailure("tool response too large")
                        reply(response)
                    elif kind == "return":
                        return message.get("value")
                    elif kind == "error":
                        raise CandidateFailure("candidate execution failed")
                    else:
                        raise CandidateFailure("invalid candidate message")
                if len(buffer) > MAX_MESSAGE:
                    raise CandidateFailure("candidate message too large")
        finally:
            selector.close()
            if process.poll() is None:
                process.kill()
            process.wait()
            process.stdin.close()
            process.stdout.close()
