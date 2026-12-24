"""Plugin-capable robot-free Isaac Sim runtime controlled by the local studio API.

This file is loaded with Isaac Sim Full Streaming ``--exec``.  A localhost-only
HTTP control queue receives the exact function calls executed by the model.
All USD mutations stay on Kit's main async loop.
"""

from __future__ import annotations

import asyncio
import json
import os
import queue
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

# Kit's Full Streaming ``--exec`` loader does not consistently preserve the
# container's PYTHONPATH. Resolve the repository's ``src`` directory from this
# file before importing the plugin registry.
SOURCE_ROOT = str(Path(__file__).resolve().parents[2])
if SOURCE_ROOT not in sys.path:
    sys.path.insert(0, SOURCE_ROOT)

import numpy as np

import omni.kit.app
import omni.timeline
import omni.usd
from omni.kit.viewport.utility import (
    capture_viewport_to_file,
    get_active_viewport,
    next_viewport_frame_async,
)
from isaacsim.core.api import World
from isaacsim.core.api.materials.preview_surface import PreviewSurface
from isaacsim.core.api.objects import VisualCuboid, VisualCylinder, VisualSphere
from isaacsim.core.utils.viewports import set_camera_view
from pxr import Gf, Sdf, UsdGeom, UsdLux

from phybench.studio.isaac_plugins import IsaacSceneContext, discover_isaac_scenes
from phybench.studio.scene_lease import SceneLease
from phybench.tasks import BUILTIN_TASKS
from phybench.core.task_selection import enabled_task_ids


CONTROL_HOST = os.environ.get("PHYBENCH_STUDIO_CONTROL_HOST", "127.0.0.1")
CONTROL_PORT = int(os.environ.get("PHYBENCH_STUDIO_CONTROL_PORT", "49120"))
CAPTURE_WRITE_TIMEOUT_S = float(os.environ.get("PHYBENCH_STUDIO_CAPTURE_WRITE_TIMEOUT_S", "15"))
# How long a control request waits for its capture. Long replayed sequences (demo recording)
# need more than the interactive default.
CONTROL_CAPTURE_TIMEOUT_S = float(os.environ.get("PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S", "300"))
# Render frames between placing a replayed sequence frame and capturing it.
SEQUENCE_SETTLE_FRAMES = max(2, int(os.environ.get("PHYBENCH_STUDIO_SEQUENCE_SETTLE_FRAMES", "4")))
BLACK_FRAME_ATTEMPTS = 3


def frame_is_black(path: Path) -> bool:
    """True for an essentially black capture (mean luminance below 3 of 255)."""

    try:
        from PIL import Image, ImageStat

        with Image.open(path) as image:
            return ImageStat.Stat(image.convert("L").resize((64, 36))).mean[0] < 3.0
    except Exception as exc:
        raise RuntimeError("viewport capture could not be decoded") from exc
CAPTURE_ROOT = Path(
    os.environ.get("PHYBENCH_STUDIO_CAPTURE_ROOT", "/workspace/phybench/runs/studio")
).resolve()
MAX_BODY = 2 * 1024 * 1024

COLORS = {
    "navy": np.array([0.025, 0.055, 0.105]),
    "table": np.array([0.22, 0.115, 0.055]),
    "steel": np.array([0.32, 0.42, 0.54]),
    "white": np.array([0.82, 0.88, 0.96]),
    "blue": np.array([0.08, 0.55, 0.95]),
    "cyan": np.array([0.10, 0.82, 0.95]),
    "amber": np.array([1.0, 0.48, 0.07]),
    "yellow": np.array([1.0, 0.78, 0.12]),
    "green": np.array([0.12, 0.88, 0.52]),
    "red": np.array([0.94, 0.10, 0.16]),
    # Narrow-spectrum red keeps seven-segment LEDs saturated after the
    # renderer's exposure and tone mapping are applied.
    "led_red": np.array([1.0, 0.006, 0.010]),
    "black": np.array([0.012, 0.018, 0.03]),
    "glass": np.array([0.12, 0.42, 0.52]),
    "brass": np.array([0.52, 0.25, 0.045]),
    "ivory": np.array([0.88, 0.90, 0.86]),
    "aluminum": np.array([0.46, 0.53, 0.61]),
    "anodized": np.array([0.055, 0.075, 0.105]),
    "acrylic": np.array([0.20, 0.70, 0.82]),
    "rubber": np.array([0.018, 0.022, 0.028]),
}


def quat_from_z(direction: np.ndarray) -> np.ndarray:
    """Return a wxyz quaternion that aligns a cylinder's local Z axis."""
    vector = np.asarray(direction, dtype=float)
    length = float(np.linalg.norm(vector))
    if length < 1e-9:
        return np.array([1.0, 0.0, 0.0, 0.0])
    target = vector / length
    cosine = float(np.clip(target[2], -1.0, 1.0))
    if cosine < -0.999999:
        return np.array([0.0, 1.0, 0.0, 0.0])
    axis = np.cross(np.array([0.0, 0.0, 1.0]), target)
    scale = float(np.sqrt(2.0 * (1.0 + cosine)))
    return np.array([scale / 2.0, axis[0] / scale, axis[1] / scale, axis[2] / scale])


app = omni.kit.app.get_app()
timeline = omni.timeline.get_timeline_interface()
timeline.stop()
context = omni.usd.get_context()
context.new_stage()
for _ in range(12):
    app.update()
stage = context.get_stage()
if stage is None:
    raise RuntimeError("Isaac Studio could not create a USD stage")

world = World(stage_units_in_meters=1.0, physics_dt=1 / 60, rendering_dt=1 / 30)
materials: dict[tuple[str, float, float, float, float], PreviewSurface] = {}
name_index = 0


def material(
    key: str,
    metallic: float = 0.0,
    roughness: float = 0.45,
    opacity: float = 1.0,
    emissive: float = 0.0,
) -> PreviewSurface:
    cache_key = (key, metallic, roughness, opacity, emissive)
    if cache_key not in materials:
        surface = PreviewSurface(
            prim_path=f"/World/StudioLooks/{key}_{len(materials)}",
            color=COLORS[key],
            metallic=float(metallic),
            roughness=float(roughness),
        )
        shader = surface.shaders_list[0]
        if opacity < 1.0:
            shader.CreateInput("opacity", Sdf.ValueTypeNames.Float).Set(float(opacity))
        if emissive > 0.0:
            shader.CreateInput("emissiveColor", Sdf.ValueTypeNames.Float3).Set(
                Gf.Vec3f(*(COLORS[key] * float(emissive)).tolist())
            )
        materials[cache_key] = surface
    return materials[cache_key]


def unique(prefix: str) -> str:
    global name_index
    name_index += 1
    return f"studio_{prefix}_{name_index}"


def box(path, position, scale, color, *, metallic=0.0, roughness=0.45, opacity=1.0, emissive=0.0):
    return world.scene.add(
        VisualCuboid(
            prim_path=path,
            name=unique("box"),
            position=np.asarray(position, dtype=float),
            size=1.0,
            scale=np.asarray(scale, dtype=float),
            visual_material=material(color, metallic, roughness, opacity, emissive),
        )
    )


def sphere(path, position, radius, color, *, metallic=0.0, roughness=0.35, opacity=1.0, emissive=0.0):
    return world.scene.add(
        VisualSphere(
            prim_path=path,
            name=unique("sphere"),
            position=np.asarray(position, dtype=float),
            radius=float(radius),
            visual_material=material(color, metallic, roughness, opacity, emissive),
        )
    )


def cylinder(
    path,
    position,
    radius,
    height,
    color,
    orientation=None,
    *,
    metallic=0.0,
    roughness=0.4,
    opacity=1.0,
    emissive=0.0,
):
    return world.scene.add(
        VisualCylinder(
            prim_path=path,
            name=unique("cylinder"),
            position=np.asarray(position, dtype=float),
            orientation=None if orientation is None else np.asarray(orientation, dtype=float),
            radius=float(radius),
            height=float(height),
            visual_material=material(color, metallic, roughness, opacity, emissive),
        )
    )


def root(task: str) -> str:
    path = f"/World/Experiments/{task}"
    UsdGeom.Xform.Define(stage, path)
    return path


from phybench.labkit.laboratory import build_workbench

build_workbench(stage)
dome = UsdLux.DomeLight.Define(stage, "/World/Lights/Dome")
dome.CreateIntensityAttr(650.0)
dome.CreateColorAttr(Gf.Vec3f(.91, .95, 1.0))
key_light = UsdLux.RectLight.Define(stage, "/World/Lights/Key")
key_light.CreateIntensityAttr(3400.0)
key_light.CreateWidthAttr(3.0)
key_light.CreateHeightAttr(2.0)
key_light.AddTranslateOp().Set(Gf.Vec3f(-1.5, -1.2, 4.5))
fill_light = UsdLux.SphereLight.Define(stage, "/World/Lights/WarmFill")
fill_light.CreateIntensityAttr(1100.0)
fill_light.CreateRadiusAttr(.42)
fill_light.CreateColorAttr(Gf.Vec3f(1.0, .95, .89))
fill_light.AddTranslateOp().Set(Gf.Vec3f(2.3, -1.4, 2.7))
rim_light = UsdLux.SphereLight.Define(stage, "/World/Lights/Rim")
rim_light.CreateIntensityAttr(1350.0)
rim_light.CreateRadiusAttr(.30)
rim_light.CreateColorAttr(Gf.Vec3f(.81, .90, 1.0))
rim_light.AddTranslateOp().Set(Gf.Vec3f(-2.2, 1.8, 3.1))


scene_plugins = discover_isaac_scenes(
    enabled_task_ids(BUILTIN_TASKS.ids()),
    IsaacSceneContext(
        stage=stage,
        world=world,
        root=root,
        box=box,
        sphere=sphere,
        cylinder=cylinder,
        quat_from_z=quat_from_z,
    ),
)
try:
    selection = context.get_selection()
    clear_selection = getattr(selection, "clear_selected_prim_paths", None)
    if callable(clear_selection):
        clear_selection()
    else:
        selection.set_selected_prim_paths([], False)
except Exception as exc:
    print(f"[phybench-studio] unable to clear stage selection: {type(exc).__name__}: {exc}", flush=True)
TASKS = tuple(scene_plugins)
if not TASKS:
    raise RuntimeError("Agent Studio found no Isaac scene plugins")
DEFAULT_TASK = os.environ.get("PHYBENCH_STUDIO_DEFAULT_TASK", "").strip() or TASKS[0]
if DEFAULT_TASK not in scene_plugins:
    raise RuntimeError(f"unknown PHYBENCH_STUDIO_DEFAULT_TASK: {DEFAULT_TASK}")
from phybench.labkit.overview import apparatus_points, fit_overview, style_apparatus

# Cache only the initial geometry. No episode-dependent framing or zoom.
overview_points = {}
for task_id in TASKS:
    task_root = f"/World/Experiments/{task_id}"
    style_apparatus(stage, task_root)
    overview_points[task_id] = apparatus_points(stage, task_root)


def overview_view(task):
    """Match the active viewport without changing any measurement intrinsics."""
    viewport = get_active_viewport()
    if viewport is not None:
        camera = UsdGeom.Camera.Get(stage, viewport.camera_path)
        if camera:
            lens = camera.GetFocalLengthAttr().Get() / camera.GetHorizontalApertureAttr().Get()
            width, height = viewport.resolution
            if height > 0 and width > 0 and lens > 0:
                return fit_overview(overview_points[task], aspect=width/height, lens=lens)
    return fit_overview(overview_points[task], aspect=16/9, lens=1.)


def capture_view(task, name):
    # Some task cameras restore their ordinary face after a paged readout.
    pose = scene_plugins[task].camera_view(name)
    return overview_view(task) if name == "overview" else pose


command_queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=128)
state_lock = threading.RLock()
state: dict[str, Any] = {
    "ready": False,
    "immersive_view": False,
    "active_task": DEFAULT_TASK,
    "session_id": "",
    "last_action": "startup",
    "commands_processed": 0,
    "started_at": time.time(),
}
scene_lease = SceneLease(timeout=max(600.0, CONTROL_CAPTURE_TIMEOUT_S + 60.0))
def hide_viewport_hud() -> bool:
    """Hide the FPS/memory/resolution overlay from the streamed viewport."""
    try:
        from omni.kit.viewport.actions.actions import toggle_hud_visibility

        toggle_hud_visibility(visible=False, use_setting=True)
        toggle_hud_visibility(visible=False)
    except Exception as exc:
        print(f"[phybench-studio] unable to hide viewport HUD: {type(exc).__name__}: {exc}", flush=True)
        return False
    return True


def show_task(task: str) -> None:
    if task not in TASKS:
        raise ValueError(f"unknown task: {task}")
    # Outdoor plugins provide their own terrain instead of the default room.
    # Set both branches on every switch so returning indoors restores it.
    room = UsdGeom.Imageable(stage.GetPrimAtPath("/World/Room"))
    if getattr(scene_plugins[task], "uses_default_room", True):
        room.MakeVisible()
    else:
        room.MakeInvisible()
    for candidate in TASKS:
        imageable = UsdGeom.Imageable(stage.GetPrimAtPath(f"/World/Experiments/{candidate}"))
        if candidate == task:
            imageable.MakeVisible()
        else:
            imageable.MakeInvisible()
    eye, target = overview_view(task)
    set_camera_view(eye=eye, target=target)


def reset_task(task: str) -> None:
    scene_plugins[task].reset()
    show_task(task)


def apply_tool(command: dict[str, Any]) -> None:
    task = str(command.get("task") or state["active_task"])
    name = str(command.get("name") or "")
    arguments = command.get("arguments") or {}
    result = command.get("result") or {}
    if not result.get("success"):
        return
    private = command.get("scene_state") or {}
    scene_plugins[task].apply_tool(name, arguments, result, private)


def process_command(command: dict[str, Any]) -> None:
    scene_lease.authorize(command, state)
    command_type = str(command.get("type") or "")
    task = str(command.get("task") or state["active_task"])
    if command_type == "switch_task":
        state["active_task"] = task
        state["session_id"] = str(command.get("session_id") or "")
        reset_task(task)
        private = command.get("scene_state") or {}
        if isinstance(private, dict):
            scene_plugins[task].sync(private)
        state["last_action"] = "switch_task"
    elif command_type == "tool":
        apply_tool(command)
        state["last_action"] = str(command.get("name") or "tool")
    elif command_type == "release_scene":
        state["last_action"] = "release_scene"
    else:
        raise ValueError(f"unknown command type: {command_type}")
    scene_lease.commit(command)
    state["scene_owner"] = scene_lease.owner
    state["commands_processed"] += 1


def update_animation() -> None:
    for scene in scene_plugins.values():
        scene.update_animation()


async def capture_for_command(command: dict[str, Any]) -> dict[str, Any] | None:
    capture = command.get("capture")
    if not isinstance(capture, dict):
        return None
    scene_lease.authorize(command, state)
    task = str(command.get("task") or state["active_task"])
    view = str(capture.get("view") or "overview")
    destination = Path(str(capture.get("path") or "")).resolve()
    try:
        destination.relative_to(CAPTURE_ROOT)
    except ValueError as exc:
        raise ValueError(f"capture path escaped run root: {destination}") from exc
    if destination.suffix.lower() != ".png":
        raise ValueError("Isaac observations must use PNG")
    destination.parent.mkdir(parents=True, exist_ok=True)
    capture_mode = str(capture.get("capture_mode") or "single")
    if capture_mode not in {"single", "sequence", "views"}:
        raise ValueError("capture_mode must be single, sequence or views")
    views = [str(item) for item in capture.get("views") or []]
    if capture_mode == "views" and not 1 <= len(views) <= 8:
        raise ValueError("views capture requires 1-8 camera names")
    try:
        frame_count = int(capture.get("frame_count") or 24)
        fps = int(capture.get("fps") or 30)
        # A replayed sequence may start part-way into the motion, so long motions can be
        # recorded in consecutive chunks of at most 64 frames.
        start_s = float(capture.get("start_s") or 0.0)
    except (TypeError, ValueError) as exc:
        raise ValueError("frame_count and fps must be integers and start_s a number") from exc
    if not 0.0 <= start_s <= 600.0:
        raise ValueError("start_s must be between 0 and 600")
    if not 1 <= frame_count <= 64:
        raise ValueError("frame_count must be between 1 and 64")
    if not 1 <= fps <= 120:
        raise ValueError("fps must be between 1 and 120")

    show_task(task)
    # A multi-view capture names its cameras in ``views``; the top-level view is
    # only a label for the observation, so the first real camera is used here.
    primary_view = views[0] if capture_mode == "views" else view
    eye, target = capture_view(task, primary_view)
    restore_overview = primary_view != "overview"

    viewport = get_active_viewport()
    if viewport is None:
        raise RuntimeError("active viewport is unavailable")
    # Real-time RTX blends a still camera's frames over time, so a material-only edit (a liquid
    # changing colour at constant volume) fades in over many frames, and small emissive parts that
    # move away (stopwatch segments) leave trails. Jumping the camera halfway to its target
    # discards that history, so the capture shows the current state even when the camera is
    # already at the requested pose.
    halfway = [float(e) + 0.5 * (float(t) - float(e)) for e, t in zip(eye, target)]

    async def discard_history() -> None:
        set_camera_view(eye=halfway, target=target)
        try:
            await next_viewport_frame_async(viewport, n_frames=3)
        finally:
            set_camera_view(eye=eye, target=target)

    await discard_history()
    replay_started = False

    async def write_capture(path: Path, *, completion_frames: int) -> None:
        helper = capture_viewport_to_file(viewport, file_path=str(path), is_hdr=False)
        await helper.wait_for_result(completion_frames=completion_frames)
        # The PNG is encoded and written off the render thread; on a busy host that can
        # take far longer than a few app updates.  Wait by wall-clock time until the file
        # exists and its size has stopped changing, so a half-written frame is never used.
        deadline = time.monotonic() + CAPTURE_WRITE_TIMEOUT_S
        last_size = -1
        while time.monotonic() < deadline:
            size = path.stat().st_size if path.is_file() else -1
            if size > 0 and size == last_size:
                break
            last_size = size
            await app.next_update_async()
        else:
            raise RuntimeError(f"viewport capture did not produce {path} within {CAPTURE_WRITE_TIMEOUT_S:.0f} s")
        # Isaac runs as root while Agent Studio deliberately runs as the
        # ordinary repository user.  Make the immutable frame model-readable.
        path.chmod(0o644)

    async def wait_for_capture(path: Path, *, completion_frames: int = 1) -> None:
        # The viewport occasionally hands back an all-black frame (seen in rapid sequence
        # captures). No bench is ever black, so such a frame is re-taken a few frames later.
        for attempt in range(1, BLACK_FRAME_ATTEMPTS + 1):
            # A leftover file (an earlier run, or the black attempt) would pass the
            # stable-size check before the new frame is written.
            path.unlink(missing_ok=True)
            await write_capture(path, completion_frames=completion_frames)
            if not frame_is_black(path):
                return
            print(f"[phybench-studio] black frame in {path.name} (attempt {attempt}); capturing again", flush=True)
            await next_viewport_frame_async(viewport, n_frames=5)
        raise RuntimeError(f"viewport capture stayed black after {BLACK_FRAME_ATTEMPTS} attempts: {path}")

    try:
        # Camera transitions in the streaming app are eased over several
        # frames; wait until the ruler projection is fully calibrated.
        await next_viewport_frame_async(viewport, n_frames=30)
        if capture_mode == "views":
            # One still per task-owned camera, e.g. several instruments read
            # after the same intervention.  Every frame records its view.
            restore_overview = True
            frames = []
            for frame_index, frame_view in enumerate(views):
                frame_eye, frame_target = capture_view(task, frame_view)
                set_camera_view(eye=frame_eye, target=frame_target)
                await next_viewport_frame_async(viewport, n_frames=20)
                frame_path = destination if frame_index == 0 else destination.with_name(
                    f"{destination.stem}-v{frame_index}{destination.suffix}"
                )
                await wait_for_capture(frame_path, completion_frames=20)
                frames.append(
                    {
                        "frame_index": frame_index,
                        "view": frame_view,
                        "image_path": str(frame_path),
                        "mime_type": "image/png",
                    }
                )
        elif capture_mode == "single":
            await wait_for_capture(destination, completion_frames=30)
            frames = [
                {
                    "frame_index": 0,
                    "image_path": str(destination),
                    "mime_type": "image/png",
                }
            ]
        else:
            scene = scene_plugins[task]
            begin_replay = getattr(scene, "begin_capture_replay", None)
            capture_at = getattr(scene, "capture_at", None)
            end_replay = getattr(scene, "end_capture_replay", None)
            if callable(begin_replay) and callable(capture_at):
                begin_replay()
                replay_started = True
            frames = []
            for frame_index in range(frame_count):
                timestamp_s = start_s + frame_index / float(fps)
                if replay_started:
                    capture_at(timestamp_s)
                    # The stopwatch digits change between frames; without a fresh history
                    # the previous reading shows through the new one.
                    await discard_history()
                # Pose edits reach the viewport one render frame late, so wait at least two:
                # with one, every frame showed the previous timestamp and frame 0
                # the pre-replay pose.  The timestamps are encoded by the physical
                # stopwatch in the RGB scene; no numeric trajectory reaches the model.
                await next_viewport_frame_async(viewport, n_frames=SEQUENCE_SETTLE_FRAMES)
                frame_path = destination if frame_index == 0 else destination.with_name(
                    f"{destination.stem}-f{frame_index:03d}{destination.suffix}"
                )
                await wait_for_capture(frame_path, completion_frames=1)
                frames.append(
                    {
                        "frame_index": frame_index,
                        "image_path": str(frame_path),
                        "mime_type": "image/png",
                    }
                )
            if not frames:
                raise RuntimeError("sequence capture produced no frames")
        with state_lock:
            state["last_capture"] = {
                "view": view,
                "file": destination.name,
                "capture_mode": capture_mode,
                "frame_count": len(frames),
                "fps": fps,
            }
        observation = {
            "camera": view,
            "view": view,
            "capture_mode": capture_mode,
            "frame_count": len(frames),
            "fps": fps,
            "frames": frames,
            # Keep image_path for existing artifact viewers and old clients.
            "image_path": frames[0]["image_path"],
            "mime_type": "image/png",
            "source": "isaac_viewport_rgb_sequence" if capture_mode == "sequence" else "isaac_viewport_rgb",
            "visual_reading_only": True,
            "timestamps_visible": view == "measurement",
        }
        if capture_mode == "sequence":
            observation["duration_s"] = round((len(frames) - 1) / float(fps), 6)
        if capture_mode == "views":
            observation["views"] = views
            observation["source"] = "isaac_viewport_rgb_views"
        return observation
    finally:
        if replay_started:
            end_replay = getattr(scene_plugins[task], "end_capture_replay", None)
            if callable(end_replay):
                end_replay()
        if restore_overview:
            # The WebRTC stream and the observation capture share Isaac's
            # active viewport.  A scale capture must be temporary: restore the
            # task overview before the tool result is returned, including on
            # capture failures, so the user's live stream never remains zoomed.
            overview_eye, overview_target = overview_view(task)
            set_camera_view(eye=overview_eye, target=overview_target)
            await asyncio.wait_for(next_viewport_frame_async(viewport, n_frames=30), timeout=15.0)


class ControlHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send(self, status: int, value: dict[str, Any]) -> None:
        body = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path != "/health":
            self._send(404, {"error": "not found"})
            return
        with state_lock:
            self._send(200, dict(state))

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/command":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY:
                raise ValueError("invalid body length")
            value = json.loads(self.rfile.read(length))
            if not isinstance(value, dict):
                raise ValueError("command must be an object")
            waiter = {"event": threading.Event(), "response": None, "cancelled": False}
            value["_waiter"] = waiter
            command_queue.put_nowait(value)
        except (ValueError, json.JSONDecodeError, queue.Full) as exc:
            self._send(400, {"accepted": False, "error": str(exc)})
            return
        if waiter is not None:
            timeout = CONTROL_CAPTURE_TIMEOUT_S if isinstance(value.get("capture"), dict) else 2.0
            if not waiter["event"].wait(timeout=timeout):
                waiter["cancelled"] = True
                self._send(504, {"accepted": False, "error": "Isaac capture timed out"})
                return
            response = waiter.get("response") or {
                "accepted": False,
                "error": "Isaac capture returned no response",
            }
            self._send(200 if response.get("accepted") else 500, response)
            return
        with state_lock:
            snapshot = dict(state)
        self._send(202, {"accepted": True, **snapshot})


control_server = ThreadingHTTPServer((CONTROL_HOST, CONTROL_PORT), ControlHandler)
control_thread = threading.Thread(target=control_server.serve_forever, name="studio-control", daemon=True)
control_thread.start()


async def initialize_and_run() -> None:
    await world.initialize_simulation_context_async()
    await world.reset_async()
    await app.next_update_async()
    reset_task(DEFAULT_TASK)
    timeline.play()
    with state_lock:
        state["immersive_view"] = hide_viewport_hud()
        state["ready"] = True
    print(
        f"[phybench-studio] READY tasks={','.join(TASKS)} control=http://{CONTROL_HOST}:{CONTROL_PORT}",
        flush=True,
    )
    while True:
        for _ in range(16):
            try:
                command = command_queue.get_nowait()
            except queue.Empty:
                break
            waiter = command.get("_waiter")
            if isinstance(waiter, dict) and waiter.get("cancelled"):
                continue
            try:
                with state_lock:
                    process_command(command)
                observation = await asyncio.wait_for(capture_for_command(command), timeout=CONTROL_CAPTURE_TIMEOUT_S)
                with state_lock:
                    response = {"accepted": True, **dict(state)}
                if observation is not None:
                    response["observation"] = observation
            except Exception as exc:
                with state_lock:
                    state["last_error"] = f"{type(exc).__name__}: {exc}"
                print(f"[phybench-studio] command error: {type(exc).__name__}: {exc}", flush=True)
                response = {
                    "accepted": False,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            finally:
                if isinstance(waiter, dict):
                    waiter["response"] = response
                    waiter["event"].set()
        update_animation()
        await asyncio.sleep(1 / 30)


PHYBENCH_STUDIO_STATE = {
    "world": world,
    "materials": materials,
    "control_server": control_server,
    "control_thread": control_thread,
    "state": state,
}
PHYBENCH_STUDIO_STATE["task"] = asyncio.ensure_future(initialize_and_run())
print("[phybench-studio] asynchronous setup scheduled", flush=True)
