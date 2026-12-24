"""Render robot-free benchmark transcripts as auditable Isaac Sim 3D videos.

The numerical task remains the source of scientific observations and scoring.
This runner reads ``full_result.json`` after the episode and reconstructs the
same interventions in a robot-free 3D scene.  No Franka asset or manipulation
policy is loaded.
"""

from __future__ import annotations

import json
import importlib
import math
import os
import traceback
from pathlib import Path

import numpy as np
from isaacsim import SimulationApp


TASK_ID = os.environ["PHYBENCH_ROBOT_FREE_TASK"]
OUTPUT_DIR = Path(os.environ.get("PHYBENCH_OUTPUT_DIR", "/outputs"))
EPISODE_PATH = Path(os.environ.get("PHYBENCH_EPISODE", "/outputs/full_result.json"))
FRAME_DIR = Path(os.environ.get("PHYBENCH_VIDEO_FRAMES", "/outputs/video/overview"))
SCENE_PATH = os.environ.get("PHYBENCH_SCENE_PATH", "/outputs/isaac-scene.usda")
FPS = int(os.environ.get("PHYBENCH_VIDEO_FPS", "10"))
WIDTH = int(os.environ.get("PHYBENCH_VIDEO_WIDTH", "1280"))
HEIGHT = int(os.environ.get("PHYBENCH_VIDEO_HEIGHT", "720"))

simulation_app = SimulationApp(
    {
        "headless": True,
        "width": WIDTH,
        "height": HEIGHT,
        "extra_args": [
            "--/renderer/multiGpu/enabled=false",
            "--/renderer/activeGpu=0",
            "--/rtx-transient/resourcemanager/texturestreaming/enabled=false",
        ],
    }
)

import omni.usd
from isaacsim.core.api import World
from isaacsim.core.api.materials.preview_surface import PreviewSurface
from isaacsim.core.api.objects import VisualCuboid, VisualCylinder, VisualSphere
from isaacsim.sensors.camera import Camera
from pxr import Gf, UsdLux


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
    "black": np.array([0.012, 0.018, 0.03]),
    "glass": np.array([0.12, 0.42, 0.52]),
    "purple": np.array([0.55, 0.20, 0.88]),
}


def lookat_quat(eye, target, up=(0.0, 0.0, 1.0)):
    """Return scalar-first USD camera quaternion looking along local -Z."""

    forward = np.asarray(target, dtype=np.float64) - np.asarray(eye, dtype=np.float64)
    forward /= np.linalg.norm(forward)
    z_camera = -forward
    x_camera = np.cross(up, z_camera)
    if np.linalg.norm(x_camera) < 1e-8:
        x_camera = np.cross((0., 1., 0.), z_camera)
    x_camera /= np.linalg.norm(x_camera)
    y_camera = np.cross(z_camera, x_camera)
    rotation = np.column_stack([x_camera, y_camera, z_camera])
    trace = np.trace(rotation)
    if trace > 0:
        scale = math.sqrt(trace + 1.0) * 2.0
        return np.array(
            [0.25 * scale, (rotation[2, 1] - rotation[1, 2]) / scale,
             (rotation[0, 2] - rotation[2, 0]) / scale,
             (rotation[1, 0] - rotation[0, 1]) / scale]
        )
    diagonal = int(np.argmax(np.diag(rotation)))
    j, k = (diagonal + 1) % 3, (diagonal + 2) % 3
    scale = math.sqrt(1.0 + rotation[diagonal, diagonal] - rotation[j, j] - rotation[k, k]) * 2.0
    quat = np.zeros(4)
    quat[0] = (rotation[k, j] - rotation[j, k]) / scale
    quat[diagonal + 1] = 0.25 * scale
    quat[j + 1] = (rotation[j, diagonal] + rotation[diagonal, j]) / scale
    quat[k + 1] = (rotation[k, diagonal] + rotation[diagonal, k]) / scale
    return quat / np.linalg.norm(quat)


class RenderScene:
    """Small scene builder with shared materials and an annotated recorder."""

    def __init__(self, title: str, eye, target):
        self.title = title
        self.world = World(stage_units_in_meters=1.0, physics_dt=1 / 60, rendering_dt=1 / FPS)
        self.stage = omni.usd.get_context().get_stage()
        self.materials = {}
        self._name_index = 0
        self.frame_index = 0
        FRAME_DIR.mkdir(parents=True, exist_ok=True)
        self._build_room()
        self.camera = self.world.scene.add(
            Camera(prim_path="/World/RobotFreeCamera", name="robot_free_camera", resolution=(WIDTH, HEIGHT))
        )
        self.eye = np.asarray(eye, dtype=float)
        self.target = np.asarray(target, dtype=float)

    def material(self, key, *, metallic=0.0, roughness=0.45):
        cache_key = (key, metallic, roughness)
        if cache_key not in self.materials:
            safe = f"{key}_{len(self.materials)}"
            self.materials[cache_key] = PreviewSurface(
                prim_path=f"/World/Looks/{safe}", color=COLORS[key],
                metallic=float(metallic), roughness=float(roughness),
            )
        return self.materials[cache_key]

    def _name(self, prefix):
        self._name_index += 1
        return f"{prefix}_{self._name_index}"

    def box(self, path, position, scale, color, *, metallic=0.0, roughness=0.45):
        return self.world.scene.add(VisualCuboid(
            prim_path=path, name=self._name("box"), position=np.asarray(position, dtype=float),
            size=1.0, scale=np.asarray(scale, dtype=float),
            visual_material=self.material(color, metallic=metallic, roughness=roughness),
        ))

    def sphere(self, path, position, radius, color, *, metallic=0.0, roughness=0.35):
        return self.world.scene.add(VisualSphere(
            prim_path=path, name=self._name("sphere"), position=np.asarray(position, dtype=float),
            radius=float(radius), visual_material=self.material(color, metallic=metallic, roughness=roughness),
        ))

    def cylinder(self, path, position, radius, height, color, orientation=None, *, metallic=0.0, roughness=0.4):
        return self.world.scene.add(VisualCylinder(
            prim_path=path, name=self._name("cylinder"), position=np.asarray(position, dtype=float),
            orientation=None if orientation is None else np.asarray(orientation, dtype=float),
            radius=float(radius), height=float(height),
            visual_material=self.material(color, metallic=metallic, roughness=roughness),
        ))

    def _build_room(self):
        self.box("/World/Room/Floor", (0, 0, -0.08), (8.0, 8.0, 0.12), "navy", roughness=0.8)
        self.box("/World/Room/BackWall", (0, 2.6, 2.1), (8.0, 0.10, 4.4), "navy", roughness=0.85)
        self.box("/World/Room/Table", (0, 0.15, 0.38), (4.5, 2.4, 0.18), "table", roughness=0.55)
        dome = UsdLux.DomeLight.Define(self.stage, "/World/Lights/Dome")
        dome.CreateIntensityAttr(850.0)
        dome.CreateColorAttr(Gf.Vec3f(0.70, 0.80, 1.0))
        key = UsdLux.RectLight.Define(self.stage, "/World/Lights/Key")
        key.CreateIntensityAttr(2600.0)
        key.CreateWidthAttr(3.0)
        key.CreateHeightAttr(2.0)
        key.AddTranslateOp().Set(Gf.Vec3f(-1.5, -1.2, 4.5))

    def initialize(self):
        self.world.reset()
        self.camera.set_focal_length(2.8)
        self.camera.set_world_pose(self.eye, lookat_quat(self.eye, self.target), camera_axes="usd")
        # Explicit initialization avoids a headless RTX race where lightweight
        # scenes reach their first capture before the render product is ready.
        self.camera.initialize()
        for _ in range(180):
            self.world.step(render=True)
            rgba = self.camera.get_rgba()
            if rgba is not None and rgba.size:
                break
        else:
            raise RuntimeError("Isaac camera render product did not become ready")

    def capture(self, status: str, details: str = ""):
        from PIL import Image, ImageDraw, ImageFont

        rgba = None
        for _ in range(180):
            self.world.step(render=True)
            rgba = self.camera.get_rgba()
            if rgba is not None and rgba.size:
                break
        if rgba is None or not rgba.size:
            raise RuntimeError("Isaac camera returned no frame after 180 render warm-up steps")
        image = Image.fromarray(np.asarray(rgba[..., :3], dtype=np.uint8))
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rectangle((0, 0, WIDTH, 82), fill=(4, 12, 25, 220))
        draw.rectangle((0, HEIGHT - 58, WIDTH, HEIGHT), fill=(4, 12, 25, 220))
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        bold_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        try:
            title_font = ImageFont.truetype(bold_path, 30)
            text_font = ImageFont.truetype(font_path, 21)
        except OSError:
            title_font = text_font = ImageFont.load_default()
        draw.text((24, 13), self.title, font=title_font, fill=(225, 239, 255, 255))
        draw.text((24, 48), status, font=text_font, fill=(100, 215, 255, 255))
        footer = "ROBOT-FREE · DIRECT EXPERIMENT ACTION"
        if details:
            footer += "    " + details
        draw.text((24, HEIGHT - 42), footer, font=text_font, fill=(206, 225, 247, 255))
        image.save(FRAME_DIR / f"{self.frame_index:07d}.jpg", quality=88)
        self.frame_index += 1

    def hold(self, frames, status, details=""):
        for _ in range(int(frames)):
            self.capture(status, details)

    def save(self):
        omni.usd.get_context().save_as_stage(SCENE_PATH)


def tool_results(episode, name):
    return [row["observation"] for row in episode.get("transcript", [])
            if row.get("type") == "tool_result" and row.get("name") == name and row.get("success")]


def renderer_for(task_id):
    module_name = f"phybench.tasks.{task_id}.isaac_replay"
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name == module_name:
            raise RuntimeError(f"no Isaac renderer plugin for {task_id}") from exc
        raise
    renderer = getattr(module, "render_episode", None)
    if not callable(renderer):
        raise TypeError(f"{module_name}.render_episode must be callable")
    runtime = type(
        "IsaacReplayRuntime",
        (),
        {"RenderScene": RenderScene, "tool_results": staticmethod(tool_results), "FPS": FPS},
    )
    return lambda episode: renderer(runtime, episode)


def main():
    episode = json.loads(EPISODE_PATH.read_text())
    if episode.get("task") != TASK_ID:
        raise RuntimeError(f"episode task {episode.get('task')!r} does not match {TASK_ID!r}")
    frame_count = renderer_for(TASK_ID)(episode)
    manifest = {
        "task": TASK_ID,
        "renderer": "Isaac Sim RTX Real-Time",
        "isaac_sim_version": None,
        "robot_present": False,
        "source_episode": str(EPISODE_PATH),
        "frames": frame_count,
        "fps": FPS,
        "resolution": [WIDTH, HEIGHT],
        "scene": SCENE_PATH,
    }
    (OUTPUT_DIR / "video_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("ISAAC_VIDEO_RESULT=" + json.dumps(manifest, sort_keys=True), flush=True)


exit_code = 0
try:
    main()
except BaseException:
    traceback.print_exc()
    exit_code = 1
finally:
    simulation_app.close()
raise SystemExit(exit_code)
