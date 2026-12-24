"""Render review stills of the titration bench with Isaac Sim RTX.

Reproduces the Agent Studio room, builds the task scene plugin and replays
instrument states produced by the hidden chemistry model, so every image is a
faithful example of what the visual track sends to a model.

Environment:
  PHYBENCH_OUTPUT_DIR   output directory (default /outputs)
  PHYBENCH_RENDER_MODE  rtx (real-time, as streamed) or pathtraced
  PHYBENCH_SHOTS        optional comma-separated subset of shot names
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import sys

import numpy as np
from isaacsim import SimulationApp

WIDTH = int(os.environ.get("PHYBENCH_RENDER_WIDTH", "1600"))
HEIGHT = int(os.environ.get("PHYBENCH_RENDER_HEIGHT", "900"))
MODE = os.environ.get("PHYBENCH_RENDER_MODE", "rtx")
OUTPUT = Path(os.environ.get("PHYBENCH_OUTPUT_DIR", "/outputs"))

simulation_app = SimulationApp(
    {
        "headless": True,
        "width": WIDTH,
        "height": HEIGHT,
        "renderer": "PathTracing" if MODE == "pathtraced" else "RaytracedLighting",
        "extra_args": ["--/renderer/multiGpu/enabled=false", "--/rtx-transient/resourcemanager/texturestreaming/enabled=false"],
    }
)

os.environ.setdefault("PHYBENCH_TITRATION_RENDER_QUALITY", "pathtraced" if MODE == "pathtraced" else "realtime")
import carb  # noqa: E402
import omni.replicator.core as rep  # noqa: E402
import omni.usd  # noqa: E402
from isaacsim.core.utils.viewports import set_camera_view  # noqa: E402
from PIL import Image  # noqa: E402
from pxr import UsdGeom  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stage_setup import build_room, review_camera, task_root  # noqa: E402

from phybench.studio.isaac_plugins import IsaacSceneContext  # noqa: E402
from phybench.tasks.titration import assets as A  # noqa: E402
from phybench.tasks.titration.isaac_scene import create_scene  # noqa: E402
from phybench.tasks.titration.model import TitrationModel, indicator_color  # noqa: E402

settings = carb.settings.get_settings()
settings.set("/rtx/translucency/enabled", True)
settings.set("/rtx/raytracing/fractionalCutoutOpacity", True)
for key_name, value in (
    ("/rtx/translucency/maxRefractionBounces", int(os.environ.get("PHYBENCH_REFRACTION_BOUNCES", "0") or 0)),
    ("/rtx/translucency/reflectionCutoff", float(os.environ.get("PHYBENCH_REFLECTION_CUTOFF", "0") or 0)),
):
    if value:
        settings.set(key_name, value)
if MODE == "pathtraced":
    settings.set("/rtx/pathtracing/spp", 32)
    settings.set("/rtx/pathtracing/totalSpp", 256)
    settings.set("/rtx/pathtracing/maxBounces", 12)
    settings.set("/rtx/pathtracing/optixDenoiser/enabled", True)

stage = omni.usd.get_context().get_stage()
build_room(stage)
root = task_root(stage)

started = time.time()
scene = create_scene(IsaacSceneContext(stage, None, root, None, None, None, None))
print(f"[titration-render] scene built in {time.time() - started:.1f}s", flush=True)

camera = review_camera(stage, WIDTH, HEIGHT)
render_product = rep.create.render_product("/World/ReviewCamera", (WIDTH, HEIGHT))
annotator = rep.AnnotatorRegistry.get_annotator("rgb")
annotator.attach([render_product])


def state_for(model: TitrationModel, *, sample: int, delivered_ml: float, indicator: str | None, initial: float = 0.62) -> dict:
    ph = model.ph(delivered_ml)
    colour = indicator_color(indicator, ph)
    return {
        "has_sample": True,
        "sample_id": sample,
        "addition": 0,
        "burette_level_ml": initial + delivered_ml,
        "beaker_volume_ml": 75.0 + delivered_ml,
        "ph_display": round(ph, 2),
        "indicator": indicator,
        "solution_rgb": list(colour["rgb"]),
        "solution_strength": colour["strength"],
        "last_requested_ml": 0.0,
    }


diprotic = next(TitrationModel(seed=seed, difficulty="L3") for seed in range(20) if TitrationModel(seed=seed, difficulty="L3").composition.model_family == "diprotic")
weak = TitrationModel(seed=3, difficulty="L2")
truth = diprotic.truth()
v1, v2 = truth["equivalence_volumes_ml"]

SHOTS = {
    # name: (view or explicit pose, focal length mm, state)
    "hero_overview": ("overview", 20.0, state_for(diprotic, sample=1, delivered_ml=v1 + 4.0, indicator="phenolphthalein")),
    "hero_endpoint": ((( 0.40, -0.42, 0.86), (-0.005, 0.05, 0.70)), 30.0, state_for(diprotic, sample=1, delivered_ml=v2 + 0.35, indicator="phenolphthalein")),
    "burette_meniscus": ("burette", 18.147, state_for(diprotic, sample=1, delivered_ml=23.41, indicator="phenolphthalein")),
    "ph_meter_lcd": ("ph_meter", 18.147, state_for(diprotic, sample=1, delivered_ml=v2 - 0.6, indicator="phenolphthalein")),
    "beaker_colorless": ("beaker", 18.147, state_for(weak, sample=0, delivered_ml=5.0, indicator="phenolphthalein")),
    "beaker_pink": ("beaker", 18.147, state_for(weak, sample=0, delivered_ml=weak.truth()["equivalence_volumes_ml"][0] + 0.6, indicator="phenolphthalein")),
    "beaker_methyl_orange": ("beaker", 18.147, state_for(weak, sample=0, delivered_ml=0.2, indicator="methyl_orange")),
    "beaker_bromothymol_blue": ("beaker", 18.147, state_for(weak, sample=0, delivered_ml=weak.truth()["equivalence_volumes_ml"][0] - 0.8, indicator="bromothymol_blue")),
    "detail_stopcock": (((-0.075, -0.115, 0.47 + A.STOPCOCK_Z + 0.03), (A.BURETTE_AXIS[0], A.BURETTE_AXIS[1], 0.47 + A.STOPCOCK_Z - 0.012)), 30.0, state_for(diprotic, sample=1, delivered_ml=12.0, indicator="phenolphthalein")),
    "hero_wide": (((0.62, -1.05, 1.18), (0.02, 0.10, 0.80)), 18.147, state_for(weak, sample=1, delivered_ml=weak.truth()["equivalence_volumes_ml"][0] + 0.3, indicator="phenolphthalein")),
}
for hidden_path in filter(None, os.environ.get("PHYBENCH_HIDE_PRIMS", "").split(",")):
    UsdGeom.Imageable(stage.GetPrimAtPath(hidden_path.strip())).MakeInvisible()
selected = [name.strip() for name in os.environ.get("PHYBENCH_SHOTS", "").split(",") if name.strip()] or list(SHOTS)
OUTPUT.mkdir(parents=True, exist_ok=True)
manifest = []
for _ in range(10):
    simulation_app.update()
for name in selected:
    view, focal, state = SHOTS[name]
    scene.sync(state)
    scene.bench.set_stir_angle(35.0)
    for _ in range(6):
        simulation_app.update()
    eye, target = scene.camera_view(view) if isinstance(view, str) else view
    camera.GetFocalLengthAttr().Set(float(focal)) if camera.GetFocalLengthAttr() else camera.CreateFocalLengthAttr(float(focal))
    set_camera_view(eye=np.asarray(eye, dtype=float), target=np.asarray(target, dtype=float), camera_prim_path="/World/ReviewCamera")
    started = time.time()
    rep.orchestrator.step(rt_subframes=64 if MODE == "pathtraced" else 24, delta_time=0.0)
    rgba = annotator.get_data()
    image = Image.fromarray(np.asarray(rgba)[:, :, :3])
    path = OUTPUT / f"{name}.png"
    image.save(path)
    manifest.append({"shot": name, "file": path.name, "view": view if isinstance(view, str) else "custom", "state": state, "seconds": round(time.time() - started, 2)})
    print(f"[titration-render] {name} -> {path} ({time.time() - started:.1f}s)", flush=True)

if os.environ.get("PHYBENCH_SEQUENCE"):
    # Endpoint colour change of a weak acid seen with the beaker and pH meter together.
    sequence_dir = OUTPUT / "sequence"
    sequence_dir.mkdir(parents=True, exist_ok=True)
    endpoint = weak.truth()["equivalence_volumes_ml"][0]
    camera.GetFocalLengthAttr().Set(24.0)
    for index, delivered in enumerate(np.linspace(endpoint - 1.2, endpoint + 0.8, 21)):
        scene.sync(state_for(weak, sample=2, delivered_ml=float(delivered), indicator="phenolphthalein"))
        scene.bench.set_stir_angle(35.0 + index * 23.0)
        # A static camera keeps temporal history; a cut resets it so teleported
        # LCD segments do not ghost (Studio captures always cut between views).
        set_camera_view(eye=np.array([0.9, -1.4, 1.6]), target=np.array([0.0, 0.0, 0.8]), camera_prim_path="/World/ReviewCamera")
        for _ in range(3):
            simulation_app.update()
        set_camera_view(eye=np.array([0.16, -0.36, 0.80]), target=np.array([0.115, 0.07, 0.605]), camera_prim_path="/World/ReviewCamera")
        for _ in range(6):
            simulation_app.update()
        rep.orchestrator.step(rt_subframes=32, delta_time=0.0)
        Image.fromarray(np.asarray(annotator.get_data())[:, :, :3]).save(sequence_dir / f"frame_{index:03d}.png")
        manifest.append({"shot": f"sequence_{index:03d}", "delivered_ml": float(delivered), "ph": weak.ph(float(delivered))})
    print("[titration-render] endpoint sequence rendered", flush=True)

(OUTPUT / "manifest.json").write_text(json.dumps({"mode": MODE, "width": WIDTH, "height": HEIGHT, "diprotic_truth": truth, "shots": manifest}, indent=2))
rep.orchestrator.wait_until_complete()
simulation_app.close()
