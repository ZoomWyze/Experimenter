"""Authenticated HTTP server for the interactive AI4S-Experimenter studio."""

from __future__ import annotations

import json
import mimetypes
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field, replace
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from phybench.agent.anthropic_messages import AnthropicConfig, AnthropicMessagesClient
from phybench.agent.factory import load_provider_registry_from_env
from phybench.agent.openai_responses import OpenAIConfig, ResponsesHTTPClient
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.core.execution import InfrastructureError, missing_artifacts, atomic_json

from .agent import StudioAgent, compact_for_event
from .audit import TrajectoryJournal
from .catalog import BENCHMARK_USER_MESSAGE, TASKS, get_task_config
from .retry_policy import POLICY_VERSION
from .visual_batches import VisualBatchReader
from .benchmark_identity import build_identity, catalog_task, for_task
from .session_requests import create_once, CreationGone
from phybench.tasks import BUILTIN_TASKS


HOST = os.environ.get("PHYBENCH_STUDIO_HOST", "127.0.0.1")
PORT = int(os.environ.get("PHYBENCH_STUDIO_PORT", "8098"))
RUN_ROOT = Path(os.environ.get("PHYBENCH_STUDIO_RUN_ROOT", "/workspace/phybench/runs/studio"))
ISAAC_CONTROL_URL = os.environ.get(
    "PHYBENCH_ISAAC_CONTROL_URL", "http://127.0.0.1:49120/command"
)
ISAAC_HEALTH_URL = os.environ.get(
    "PHYBENCH_ISAAC_HEALTH_URL", "http://127.0.0.1:49120/health"
)
VIEWER_ORIGIN = os.environ.get("PHYBENCH_VIEWER_ORIGIN", "http://127.0.0.1:8213")
ACCESS_TOKEN = os.environ.get("PHYBENCH_STUDIO_ACCESS_TOKEN", "")
# How long Isaac may take for one capture (a replayed sequence renders frame by frame). The
# Isaac runtime reads the same variable; Studio waits a little longer so Isaac reports its own
# timeout first.
CAPTURE_TIMEOUT_S = float(os.environ.get("PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S", "300"))
STATIC_ROOT = Path(__file__).resolve().parent / "static"
MAX_BODY = 2 * 1024 * 1024
MAX_MESSAGE_CHARS = 12000
MAX_SESSIONS = 24
CHAT_SLOT = threading.BoundedSemaphore(1)
DEFAULT_STUDIO_MODELS = (
    "gpt-5.6-sol",
    "gpt-5.6-terra",
    "gpt-5.6-luna",
)
DEFAULT_ANTHROPIC_STUDIO_MODELS: tuple[str, ...] = ()
def _model_list(variable: str, fallback: tuple[str, ...]) -> list[str]:
    raw = os.environ.get(variable, ",".join(fallback))
    return [item.strip() for item in raw.split(",") if item.strip()]


DEFAULT_TASK_ID = os.environ.get("PHYBENCH_STUDIO_DEFAULT_TASK", "").strip() or next(
    iter(TASKS)
)
if DEFAULT_TASK_ID not in TASKS:
    raise RuntimeError(f"unknown PHYBENCH_STUDIO_DEFAULT_TASK: {DEFAULT_TASK_ID}")


if len(ACCESS_TOKEN) < 32:
    raise RuntimeError("PHYBENCH_STUDIO_ACCESS_TOKEN must contain at least 32 characters")


def scene_matches_session(scene, session):
    return bool(scene.get("ready") and scene.get("session_id") == session.session_id
                and scene.get("active_task") == session.task_id)


def _json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")


def _post_json(url: str, value: dict[str, Any], timeout: float = 2.0) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=_json_bytes(value),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def _get_json(url: str, timeout: float = 1.5) -> dict[str, Any]:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.load(response)


def _recover_stale_scene() -> None:
    """Release an Isaac lease left by a previous Studio process.

    The Studio semaphore is held by the caller, so no episode in this
    process can be starting concurrently.  A process restart can nevertheless
    leave Isaac's in-memory lease owned by a session that no longer exists;
    release that owner before creating the next episode.
    """
    try:
        scene = _get_json(ISAAC_HEALTH_URL, timeout=1.5)
        owner = str(scene.get("scene_owner") or scene.get("session_id") or "")
        task = str(scene.get("active_task") or "")
        if not owner or not task:
            return
        released = _post_json(
            ISAAC_CONTROL_URL,
            {"type": "release_scene", "task": task, "session_id": owner},
            timeout=3.0,
        )
        if not released.get("accepted"):
            raise InfrastructureError("Isaac stale scene release rejected")
    except Exception as exc:
        # A healthy runtime with no lease is normal; other failures are kept
        # as a warning and the normal switch_task path reports the real cause.
        print(f"[phybench-studio] stale scene recovery skipped: {type(exc).__name__}: {exc}", flush=True)


@dataclass
class Session:
    session_id: str
    task_id: str
    seed: int
    benchmark_difficulty: str | None
    output_dir: Path
    lab: Any
    client: ResponsesHTTPClient
    journal: TrajectoryJournal
    events: list[dict[str, Any]] = field(default_factory=list)
    event_sequence: int = 0
    busy: bool = False
    lock: threading.RLock = field(default_factory=threading.RLock)
    agent: StudioAgent | None = None

    def switch_scene(self, *, claim: bool = False) -> None:
        state = getattr(self.lab, "scene_state", None)
        response = _post_json(ISAAC_CONTROL_URL, {
            "type": "switch_task", "task": self.task_id, "session_id": self.session_id,
            "seed": self.seed, "benchmark_difficulty": self.benchmark_difficulty,
            "scene_state": state() if callable(state) else {}, "claim_scene": claim,
        }, timeout=3.0)
        if not response.get("accepted"):
            raise InfrastructureError("Isaac scene switch rejected")
        if claim and response.get("scene_owner") != self.session_id:
            raise InfrastructureError("Isaac runtime did not grant episode scene ownership")
        self.emit("scene_update", {"name": "switch_task", "scene": compact_for_event(response)})

    def emit(self, event_type: str, payload: dict[str, Any]) -> None:
        with self.lock:
            self.event_sequence += 1
            event = {
                "seq": self.event_sequence,
                "time": time.time(),
                "type": event_type,
                **payload,
            }
            self.journal.append(event)
            self.events.append(event)
            if len(self.events) > 4000:
                self.events = self.events[-3000:]

    def send_scene(
        self,
        name: str,
        arguments: dict[str, Any],
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        command = {
            "type": "tool",
            "task": self.task_id,
            "session_id": self.session_id,
            "name": name,
            "arguments": arguments,
            "result": result,
        }
        scene_state = getattr(self.lab, "scene_state", None)
        if callable(scene_state):
            # Privileged state synchronizes the renderer with the numerical
            # environment.  It is sent only to localhost Isaac control and is
            # never copied into model-visible tool results or UI events.
            command["scene_state"] = scene_state()
        capture_spec = None
        capture_request = getattr(self.lab, "capture_request", None)
        if callable(capture_request):
            capture_spec = capture_request(name, arguments, result)
        capture = isinstance(capture_spec, dict) and bool(result.get("success"))
        if capture:
            frames = self.output_dir / "frames"
            frames.mkdir(parents=True, exist_ok=True)
            view = str(capture_spec.get("view") or "overview")
            tag = str(capture_spec.get("tag") or view)
            safe_tag = "".join(char for char in tag if char.isalnum() or char in "_.-")[:63]
            filename = f"{int(time.time() * 1000)}-{safe_tag or view}.png"
            command["capture"] = {
                "view": view,
                "path": str(frames / filename),
                "capture_mode": str(capture_spec.get("capture_mode") or "single"),
                "frame_count": int(capture_spec.get("frame_count") or 24),
                "fps": int(capture_spec.get("fps") or 30),
            }
            if capture_spec.get("views"):
                command["capture"]["views"] = [str(item) for item in capture_spec["views"]]
        try:
            response = _post_json(ISAAC_CONTROL_URL, command, timeout=CAPTURE_TIMEOUT_S + 15.0 if capture else 3.0)
        except Exception as exc:
            self.emit(
                "scene_warning",
                {"message": f"Isaac control unavailable: {type(exc).__name__}: {exc}"},
            )
            raise InfrastructureError("Isaac control or capture unavailable") from exc
        else:
            if not response.get("accepted"):
                raise InfrastructureError("Isaac command rejected")
            captured = response.get("observation")
            if capture and (not isinstance(captured, dict) or not (captured.get("image_path") or captured.get("frames"))):
                raise InfrastructureError("Isaac capture returned no images")
            if capture and capture_spec.get("capture_mode") == "views":
                frames = captured.get("frames", [])
                delivered = {row.get("view") for row in frames
                             if isinstance(row, dict) and row.get("image_path")}
                if not set(capture_spec.get("views", [])).issubset(delivered):
                    raise InfrastructureError("Isaac capture omitted a required instrument view")
            if capture and isinstance(captured, dict):
                observation = result.setdefault("observation", {})
                if isinstance(observation, dict):
                    observation.update(captured)
                callback = (getattr(self.lab, "on_capture_prepared", None)
                            or getattr(self.lab, "on_capture_succeeded", None))
                if callable(callback):
                    callback(name, arguments, captured)
            self.emit("scene_update", {"name": name, "scene": compact_for_event(response)})
            return response

    def start_chat(self, message: str) -> None:
        with self.lock:
            if self.busy:
                raise RuntimeError("the model is already handling a message")
            assert self.agent is not None
            message = self.agent.prepare_message(message)
            if len(message) > MAX_MESSAGE_CHARS:
                raise ValueError(f"message must contain 1-{MAX_MESSAGE_CHARS} characters")
            if not CHAT_SLOT.acquire(blocking=False):
                raise RuntimeError("another model turn is active; wait for it to finish")
            self.busy = True

        def worker() -> None:
            failure_class = None
            try:
                assert self.agent is not None
                try:
                    self.switch_scene(claim=True)
                except (OSError, TimeoutError, urllib.error.URLError, json.JSONDecodeError, InfrastructureError):
                    failure_class = "image_transport"
                    raise
                self.agent.chat(message)
                if self.agent.terminal_status:
                    from phybench.tasks import get_task
                    required = get_task(self.task_id).track("visual").required_artifacts
                    missing = missing_artifacts(self.output_dir, required)
                    if missing:
                        raise InfrastructureError("Missing episode artifacts: " + ", ".join(missing))
            except Exception as exc:
                if self.agent is not None:
                    self.agent.fail("Model, renderer, or artifact infrastructure failed",
                                    force=self.agent.terminal_status == "submitted",
                                    failure_class=failure_class)
                self.emit(
                    "error",
                    {"message": f"{type(exc).__name__}: {exc}", "recoverable": False},
                )
                self.emit("status", {"state": "error", "terminal": True, "label": "本轮执行失败，请新建评测"})
            finally:
                try:
                    released = _post_json(ISAAC_CONTROL_URL, {"type": "release_scene", "task": self.task_id,
                                                             "session_id": self.session_id}, timeout=3.0)
                    if not released.get("accepted"):
                        raise InfrastructureError("Isaac scene release rejected")
                except Exception as exc:
                    self.emit("scene_warning", {"message": f"Scene release failed: {type(exc).__name__}"})
                finally:
                    with self.lock:
                        self.busy = False
                    CHAT_SLOT.release()

        try:
            threading.Thread(target=worker, name=f"studio-{self.session_id}", daemon=True).start()
        except Exception:
            self.busy = False
            CHAT_SLOT.release()
            raise


def run_dir_name(task_id: str, model: str, session_id: str) -> str:
    """Name a Studio run folder.

    The hidden level is left out on purpose: tool results can carry file paths,
    and the three levels must look the same to the model.  The level is kept in
    the trajectory journal instead.
    """

    model_slug = "".join(char for char in model.lower() if char.isalnum() or char in ".-")[:63]
    return f"{time.strftime('%Y%m%d-%H%M%S')}-{task_id}-{model_slug}-{session_id[:6]}"


class SessionManager:
    """Owns sessions and the configured model providers.

    A deployment may configure the Responses API, the Anthropic Messages API,
    or both; every model in ``allowed_models`` is routed to the provider that
    declares it, and each provider presents the same client contract.
    """

    # Defaults so a partially constructed manager (tests, probes) still routes.
    openai_config: OpenAIConfig | None = None
    anthropic_config: AnthropicConfig | None = None
    anthropic_models: frozenset = frozenset()

    def __init__(self):
        self.sessions: dict[str, Session] = {}
        self.lock = threading.RLock()
        self.client = None
        registry = load_provider_registry_from_env(
            default_openai_models=DEFAULT_STUDIO_MODELS,
            default_anthropic_models=DEFAULT_ANTHROPIC_STUDIO_MODELS,
            default_model_override=os.environ.get("PHYBENCH_STUDIO_DEFAULT_MODEL", "").strip() or None,
        )
        self._registry = registry
        self.openai_config = registry.openai_config
        self.anthropic_config = registry.anthropic_config
        self.anthropic_models = registry.anthropic_models
        self.allowed_models = registry.allowed_models
        self.client = self.client_for_model(registry.default_model)
        self.base_config = self.client.config

    def normalize_model(self, value: Any = None) -> str:
        selected = str(value or self.base_config.model).strip()
        if selected not in self.allowed_models:
            raise ValueError(f"unknown Studio model: {selected or '<empty>'}")
        return selected

    def client_for_model(self, model: str):
        current = getattr(self, "client", None)
        if current is not None and getattr(current.config, "model", None) == model:
            return current
        cache = getattr(self, "_clients", None)
        if cache is None:
            cache = {}
            self._clients = cache
        if model not in cache:
            if model in self.anthropic_models:
                cache[model] = AnthropicMessagesClient(replace(self.anthropic_config, model=model))
            else:
                cache[model] = ResponsesHTTPClient(replace(self.openai_config or self.base_config, model=model))
        return cache[model]

    def benchmark_identity(self, tasks, difficulty, model=None):
        return build_identity(tasks, difficulty, self.client_for_model(self.normalize_model(model)))

    def create(self, task_id: str, seed: int, benchmark_difficulty: str | None = None,
               model: str | None = None, session_mode: str = "benchmark", expected_identity=None,
               request_id=None) -> Session:
        if request_id is not None:
            arguments=dict(task=task_id,seed=seed,difficulty=benchmark_difficulty,model=model,
                           session_mode=session_mode,expected_identity=expected_identity)
            with self.lock:
                return create_once(RUN_ROOT,request_id,arguments,self.sessions,
                    lambda:self.create(task_id,seed,benchmark_difficulty,model,session_mode,expected_identity))
        if not CHAT_SLOT.acquire(blocking=False):
            raise RuntimeError("another episode owns the scene; wait for it to finish")
        try:
            return self._create(task_id, seed, benchmark_difficulty, model, session_mode, expected_identity)
        finally:
            CHAT_SLOT.release()

    def _create(
        self,
        task_id: str,
        seed: int,
        benchmark_difficulty: str | None = None,
        model: str | None = None,
        session_mode: str = "benchmark",
        expected_identity=None,
    ) -> Session:
        if session_mode not in ("benchmark", "interactive"):
            raise ValueError("session_mode must be benchmark or interactive")
        from phybench.core.admission import validate_run_scope
        validate_run_scope(seed, development=session_mode == "interactive", task_ids=(task_id,))
        _recover_stale_scene()
        task = get_task_config(task_id)
        benchmark_difficulty = task.normalize_difficulty(benchmark_difficulty)
        selected_model = self.normalize_model(model)
        client = self.client_for_model(selected_model)
        bound_identity = None
        if expected_identity is not None:
            bound_identity = for_task(build_identity([task_id], benchmark_difficulty, client), task_id)
            if bound_identity != expected_identity:
                raise ValueError('Benchmark identity changed before session creation')
        with self.lock:
            if len(self.sessions) >= MAX_SESSIONS:
                idle = [item for item in self.sessions.values() if not item.busy]
                if not idle:
                    raise RuntimeError("session capacity reached")
                oldest = min(idle, key=lambda item: item.events[0]["time"] if item.events else 0)
                self.sessions.pop(oldest.session_id, None)
        plugin = get_robot_free_plugin(task_id)
        session_id = secrets.token_hex(8)
        output_dir = RUN_ROOT / run_dir_name(task_id, selected_model, session_id)
        factory = plugin.create_visual_lab or plugin.create_lab
        factory_kwargs: dict[str, Any] = {"seed": int(seed), "output_dir": output_dir}
        if benchmark_difficulty is not None:
            factory_kwargs["difficulty"] = benchmark_difficulty
        lab = factory(**factory_kwargs)
        journal = TrajectoryJournal(
            output_dir,
            session_id=session_id,
            task_id=task_id,
            seed=int(seed),
            model=client.config.model,
            benchmark_difficulty=benchmark_difficulty,
        )
        session = Session(
            session_id=session_id,
            task_id=task_id,
            seed=int(seed),
            benchmark_difficulty=benchmark_difficulty,
            output_dir=output_dir,
            lab=lab,
            client=client,
            journal=journal,
        )
        session.agent = StudioAgent(
            session_mode=session_mode,
            task=task,
            lab=lab,
            output_dir=output_dir,
            emit=session.emit,
            update_scene=session.send_scene,
            client=client,
        )
        contract = session.agent.request_contract()
        if bound_identity is not None:
            if for_task(build_identity([task_id], benchmark_difficulty, client), task_id) != bound_identity:
                raise RuntimeError('Benchmark identity changed while creating session')
            session.agent.benchmark_identity = bound_identity
        session.emit(
            "session_start",
            {
                "task": task.public(),
                "seed": int(seed),
                # Audit/UI metadata only. StudioAgent.request_contract does not
                # contain this value, so the model cannot see the selected tier.
                "benchmark_difficulty": benchmark_difficulty,
                "model": client.config.model,
                "system_instructions": contract["system_instructions"],
                "agent_input": contract,
                "provenance": session.agent.provenance,
                "session_mode": session_mode,
                "benchmark_user_message": contract["benchmark_user_message"],
                "run_dir": str(output_dir),
            },
        )
        try:
            session.switch_scene()
        except Exception as exc:
            session.emit(
                "scene_warning",
                {"message": f"Isaac control unavailable: {type(exc).__name__}: {exc}"},
            )
        with self.lock:
            self.sessions[session_id] = session
        atomic_json(RUN_ROOT/'.session-index'/(session_id+'.json'),
                    dict(output_directory=output_dir.relative_to(RUN_ROOT).as_posix()))
        return session

    def get(self, session_id: str) -> Session:
        with self.lock:
            session = self.sessions.get(session_id)
        if session is None:
            raise KeyError("unknown session")
        return session

    def result_path(self, session_id):
        """Recover already committed outcomes after process restart/eviction."""
        import re
        if not re.fullmatch(r'[a-f0-9]{16}',session_id):raise KeyError('unknown session')
        try:return self.get(session_id).output_dir/'result.json'
        except KeyError:pass
        index=RUN_ROOT/'.session-index'/(session_id+'.json')
        if not index.is_file():raise KeyError('unknown session')
        record=json.loads(index.read_text(encoding='utf8'))
        if not isinstance(record,dict) or not isinstance(record.get('output_directory'),str):
            raise ValueError('invalid session index')
        relative=record['output_directory']
        directory=(RUN_ROOT/relative).resolve()
        if not directory.is_relative_to(RUN_ROOT.resolve()):raise ValueError('invalid session index')
        return directory/'result.json'


MANAGER: SessionManager | None = None


class StudioHandler(BaseHTTPRequestHandler):
    server_version = "AI4S-Experimenter-Studio/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[studio-http] {self.address_string()} {fmt % args}", flush=True)

    def _send(
        self,
        status: int,
        body: bytes,
        content_type: str,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: Any) -> None:
        self._send(status, _json_bytes(value), "application/json; charset=utf-8")

    def _authenticated(self) -> bool:
        authorization = self.headers.get("Authorization", "")
        if authorization.startswith("Bearer ") and secrets.compare_digest(
            authorization[7:], ACCESS_TOKEN
        ):
            return True
        jar = cookies.SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except cookies.CookieError:
            return False
        morsel = jar.get("phybench_studio")
        return bool(morsel and secrets.compare_digest(morsel.value, ACCESS_TOKEN))

    def _login(self, parsed) -> bool:
        supplied = parse_qs(parsed.query).get("token", [""])[0]
        if not supplied or not secrets.compare_digest(supplied, ACCESS_TOKEN):
            return False
        self._send(
            303,
            b"",
            "text/plain",
            {
                "Location": "/",
                "Set-Cookie": (
                    f"phybench_studio={ACCESS_TOKEN}; HttpOnly; SameSite=Strict; "
                    "Path=/; Max-Age=86400"
                ),
            },
        )
        return True

    def _require_auth(self, parsed) -> bool:
        if self._authenticated():
            return True
        if parsed.path == "/" and self._login(parsed):
            return False
        self._send(
            401,
            b"AI4S-Experimenter Studio requires its private access URL.",
            "text/plain; charset=utf-8",
        )
        return False

    def _body(self) -> dict[str, Any]:
        if self.headers.get("X-PhyBench-Studio") != "1":
            raise ValueError("missing studio request header")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("invalid Content-Length") from exc
        if length <= 0 or length > MAX_BODY:
            raise ValueError("request body is empty or too large")
        value = json.loads(self.rfile.read(length))
        if not isinstance(value, dict):
            raise ValueError("JSON body must be an object")
        return value

    def _proxy(self, target: str) -> None:
        try:
            with urllib.request.urlopen(target, timeout=10) as response:
                body = response.read()
                content_type = response.headers.get_content_type()
        except Exception as exc:
            self._send(
                502,
                f"NVIDIA viewer unavailable: {type(exc).__name__}: {exc}".encode(),
                "text/plain; charset=utf-8",
            )
            return
        self._send(200, body, content_type)

    def do_GET(self) -> None:  # noqa: N802
        assert MANAGER is not None
        parsed = urlparse(self.path)
        if not self._require_auth(parsed):
            return
        path = parsed.path
        query = parse_qs(parsed.query)
        if path == "/":
            self._send(200, (STATIC_ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
            return
        if path.startswith("/static/"):
            candidate = (STATIC_ROOT / unquote(path[len("/static/") :])).resolve()
            try:
                candidate.relative_to(STATIC_ROOT.resolve())
            except ValueError:
                self._json(403, {"error": "static path escaped asset directory"})
                return
            if not candidate.is_file():
                self._json(404, {"error": "static asset not found"})
                return
            self._send(
                200,
                candidate.read_bytes(),
                mimetypes.guess_type(candidate.name)[0] or "application/octet-stream",
            )
            return
        if path.startswith("/viewer"):
            suffix = path[len("/viewer") :] or "/"
            if suffix == "/":
                suffix = "/index.html"
            self._proxy(VIEWER_ORIGIN.rstrip("/") + suffix)
            return
        if path.startswith("/assets/"):
            self._proxy(VIEWER_ORIGIN.rstrip("/") + path)
            return
        if path == "/api/health":
            try:
                isaac = _get_json(ISAAC_HEALTH_URL)
            except Exception as exc:
                isaac = {"ready": False, "error": f"{type(exc).__name__}: {exc}"}
            self._json(
                200,
                {
                    "ok": True,
                    "model": MANAGER.client.config.model,
                    "default_model": MANAGER.base_config.model,
                    "models": list(MANAGER.allowed_models),
                    "isaac": isaac,
                    "viewer_origin": "/viewer/",
                },
            )
            return
        if path == "/api/catalog":
            self._json(
                200,
                {
                    "tasks": [catalog_task(task) for task in TASKS.values()],
                    "registered_identification_tasks": sorted(task.id for task in BUILTIN_TASKS.values()
                        if task.metadata.get('task_type') == 'identification' and task.id != 'gravity'),
                    "default_task": DEFAULT_TASK_ID,
                    "benchmark_user_message": BENCHMARK_USER_MESSAGE,
                    "session_creation_protocol": "durable-idempotent-v1",
                    "retry_policy_version": POLICY_VERSION,
                    "visual_retry_policy": VisualBatchReader.policy(),
                },
            )
            return
        if path == "/api/events":
            try:
                session = MANAGER.get(str(query.get("session_id", [""])[0]))
                after = int(query.get("after", ["0"])[0])
            except (KeyError, ValueError) as exc:
                self._json(404, {"error": str(exc)})
                return
            with session.lock:
                events = [event for event in session.events if int(event["seq"]) > after]
                busy = session.busy
            scene = None
            try:
                scene = _get_json(ISAAC_HEALTH_URL, timeout=1.5)
            except Exception as exc:
                scene = {"ready": False, "error": f"{type(exc).__name__}: {exc}"}
            scene_match = scene_matches_session(scene, session)
            self._json(200, {"events": events, "busy": busy, "last_seq": session.event_sequence,
                             "benchmark_started": session.agent._benchmark_started,
                             "scene": scene, "scene_match": scene_match})
            return
        if path == "/api/evaluation":
            try:
                result_path = MANAGER.result_path(str(query.get("session_id", [""])[0]))
            except KeyError as exc:
                self._json(404, {"error": str(exc)})
                return
            except (OSError, ValueError):
                self._json(500, {"error": "durable session index unavailable"})
                return
            if not result_path.is_file():
                self._json(409, {"error": "experiment must be submitted before evaluation"})
                return
            try:
                result = json.loads(result_path.read_text())
            except (OSError, json.JSONDecodeError) as exc:
                self._json(500, {"error": f"evaluation result is unreadable: {exc}"})
                return
            self._json(200, result)
            return
        if path.startswith("/api/artifact/"):
            parts = [unquote(item) for item in path.split("/") if item]
            if len(parts) != 4:
                self._json(404, {"error": "invalid artifact path"})
                return
            _, _, session_id, filename = parts
            try:
                session = MANAGER.get(session_id)
            except KeyError as exc:
                self._json(404, {"error": str(exc)})
                return
            candidate = (session.output_dir / "frames" / filename).resolve()
            try:
                candidate.relative_to((session.output_dir / "frames").resolve())
            except ValueError:
                self._json(403, {"error": "artifact escaped frame directory"})
                return
            if not candidate.is_file():
                self._json(404, {"error": "artifact not found"})
                return
            self._send(
                200,
                candidate.read_bytes(),
                mimetypes.guess_type(candidate.name)[0] or "application/octet-stream",
            )
            return
        self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        assert MANAGER is not None
        parsed = urlparse(self.path)
        if not self._require_auth(parsed):
            return
        try:
            body = self._body()
        except (ValueError, json.JSONDecodeError) as exc:
            self._json(400, {"error": str(exc)})
            return
        if parsed.path == "/api/benchmark-identity":
            try:
                identity = MANAGER.benchmark_identity(body.get('tasks'), body.get('difficulty'), body.get('model'))
            except (ValueError, RuntimeError) as exc:
                self._json(400, {'error': str(exc)})
                return
            self._json(200, identity)
            return
        if parsed.path == "/api/session":
            try:
                task_id = str(body.get("task") or DEFAULT_TASK_ID)
                seed = body.get("seed", 0)
                benchmark_difficulty = body.get("difficulty")
                model = body.get("model")
                identity_args = {'expected_identity': body['benchmark_identity']} if 'benchmark_identity' in body else {}
                if 'request_id' in body:identity_args['request_id']=body['request_id']
                session = MANAGER.create(task_id, seed, benchmark_difficulty, model,
                                         session_mode=body.get("session_mode", "benchmark"), **identity_args)
            except CreationGone as exc:
                self._json(410, {'error': str(exc)})
                return
            except (ValueError, RuntimeError) as exc:
                self._json(400, {"error": str(exc)})
                return
            self._json(
                201,
                {
                    "session_id": session.session_id,
                    "task": get_task_config(task_id).public(),
                    "seed": seed,
                    "difficulty": session.benchmark_difficulty,
                    "model": session.client.config.model,
                    "session_mode": session.agent.session_mode,
                    "benchmark_identity": getattr(session.agent, 'benchmark_identity', None),
                },
            )
            return
        if parsed.path == "/api/chat":
            try:
                session = MANAGER.get(str(body.get("session_id") or ""))
                session.start_chat(str(body.get("message") or ""))
            except KeyError as exc:
                self._json(404, {"error": str(exc)})
                return
            except (ValueError, RuntimeError) as exc:
                self._json(409, {"error": str(exc)})
                return
            self._json(202, {"accepted": True, "session_id": session.session_id})
            return
        self._json(404, {"error": "not found"})


def main() -> int:
    global MANAGER
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    MANAGER = SessionManager()
    server = ThreadingHTTPServer((HOST, PORT), StudioHandler)
    print(
        f"PHYBENCH_STUDIO_READY=http://{HOST}:{PORT} model={MANAGER.client.config.model} "
        f"isaac_control={ISAAC_CONTROL_URL}",
        flush=True,
    )
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
