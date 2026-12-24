"""Record an Isaac Sim demo of the acid-base titration benchmark.

The demo has three parts:

1. an apparatus tour that names the authored assets,
2. a replay of a real episode: the reference agent runs the visual-track lab,
   and every tool call is shown with the instrument views the visual track
   returns, a live tool trajectory and the titration curve built from the
   readings,
3. the evaluator's verdict for that episode.

Chemistry, readings and the score come from the task plugin; this script only
drives cameras and composites the overlay.  Run it inside the Isaac Sim image.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
from isaacsim import SimulationApp

SCENE_WIDTH = int(os.environ.get("PHYBENCH_DEMO_WIDTH", "1280"))
SCENE_HEIGHT = int(os.environ.get("PHYBENCH_DEMO_HEIGHT", "720"))
PANEL_WIDTH = int(os.environ.get("PHYBENCH_DEMO_PANEL", "360"))
FPS = int(os.environ.get("PHYBENCH_DEMO_FPS", "24"))
SEED = int(os.environ.get("PHYBENCH_SEED", "7"))
DIFFICULTY = os.environ.get("PHYBENCH_DIFFICULTY", "L1")
OUTPUT = Path(os.environ.get("PHYBENCH_OUTPUT_DIR", "/outputs"))
SUBFRAMES = int(os.environ.get("PHYBENCH_DEMO_SUBFRAMES", "8"))
# "annotated" composites the tool trajectory panel; "clean" records the
# simulation alone, with no overlay of any kind.
STYLE = os.environ.get("PHYBENCH_DEMO_STYLE", "annotated").strip().lower()
if STYLE not in {"annotated", "clean"}:
    raise SystemExit(f"PHYBENCH_DEMO_STYLE must be annotated or clean, got {STYLE!r}")
if STYLE == "clean":
    PANEL_WIDTH = 0
TOUR_SECONDS = float(os.environ.get("PHYBENCH_DEMO_TOUR_SECONDS", "20"))
RUN_SECONDS = float(os.environ.get("PHYBENCH_DEMO_RUN_SECONDS", "48"))
RESULT_SECONDS = float(os.environ.get("PHYBENCH_DEMO_RESULT_SECONDS", "12"))

simulation_app = SimulationApp(
    {
        "headless": True,
        "width": SCENE_WIDTH,
        "height": SCENE_HEIGHT,
        "renderer": "RaytracedLighting",
        "extra_args": ["--/renderer/multiGpu/enabled=false", "--/rtx-transient/resourcemanager/texturestreaming/enabled=false"],
    }
)

sys.path.insert(0, str(Path(__file__).resolve().parent))

import omni.replicator.core as rep  # noqa: E402
import omni.usd  # noqa: E402
from isaacsim.core.utils.viewports import set_camera_view  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from stage_setup import build_room, review_camera, task_root  # noqa: E402

from phybench.studio.isaac_plugins import IsaacSceneContext  # noqa: E402
from phybench.tasks.titration import assets as A  # noqa: E402
from phybench.tasks.titration.isaac_scene import create_scene  # noqa: E402
from phybench.tasks.titration.robot_free import (  # noqa: E402
    TitrationVisualLab,
    evaluate_episode,
    reference_solve,
)

FONT_DIR = Path(__file__).resolve().parents[3] / "studio" / "static" / "vendor" / "fonts"
INK = (232, 238, 240)
DIM = (150, 165, 172)
ACCENT = (235, 118, 179)
BLUE = (141, 174, 240)
PANEL_BG = (16, 22, 24)


def font(size: int, bold: bool = False):
    for candidate in (
        FONT_DIR / ("KaTeX_SansSerif-Bold.ttf" if bold else "KaTeX_SansSerif-Regular.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ):
        try:
            return ImageFont.truetype(str(candidate), size)
        except OSError:
            continue
    return ImageFont.load_default()


FONTS = {
    "title": font(21, True),
    "label": font(13, True),
    "body": font(14),
    "mono": font(15, True),
    "small": font(12),
    "caption": font(24, True),
    "caption_small": font(15),
}


# ---------------------------------------------------------------------------
# Episode: the reference agent drives the real visual-track lab.


class RecordingLab(TitrationVisualLab):
    """Visual lab that keeps the instrument state behind every tool call."""

    def __init__(self, **kwargs):
        self.timeline: list[dict] = []
        super().__init__(**kwargs)

    def _result(self, name, result):
        public = super()._result(name, result)
        arguments: dict = {}
        for row in reversed(self._transcript):
            if row.get("type") == "tool_call" and row.get("name") == name:
                arguments = dict(row.get("arguments") or {})
                break
        sample = self._current()
        reading = None
        if sample is not None and sample["readings"]:
            row = sample["readings"][-1]
            reading = {
                "burette_ml": float(row["burette_reading_ml"]),
                "delivered_ml": float(row["delivered_ml"]),
                "ph": float(row["ph_display"]),
                "colour": row["color"],
            }
        elif sample is not None:
            reading = {
                "burette_ml": float(sample["initial_reading_ml"]),
                "delivered_ml": 0.0,
                "ph": float(sample["initial_ph_display"]),
                "colour": "colorless",
            }
        self.timeline.append(
            {
                "name": name,
                "arguments": arguments,
                "success": bool(public.get("success")),
                "sample_id": None if sample is None else int(sample["sample_id"]),
                "reading": reading,
                "scene_state": self.scene_state(),
            }
        )
        return public


episode_started = time.time()
lab = RecordingLab(seed=SEED, output_dir=OUTPUT / "episode", difficulty=DIFFICULTY)
reference_solve(lab)
evaluation = evaluate_episode(lab, lab.submitted_answer)
timeline = [row for row in lab.timeline if row["name"] != "help"]
truth = evaluation["truth"]
answer = lab.submitted_answer
print(
    f"[titration-demo] episode: {len(timeline)} tool calls, score {evaluation['score']:.3f}, "
    f"passed={evaluation['passed']} in {time.time() - episode_started:.1f}s",
    flush=True,
)

# ---------------------------------------------------------------------------
# Stage.

stage = omni.usd.get_context().get_stage()
build_room(stage)
scene = create_scene(IsaacSceneContext(stage, None, task_root(stage), None, None, None, None))
bench = scene.bench
camera = review_camera(stage, SCENE_WIDTH, SCENE_HEIGHT)
render_product = rep.create.render_product("/World/ReviewCamera", (SCENE_WIDTH, SCENE_HEIGHT))
annotator = rep.AnnotatorRegistry.get_annotator("rgb")
annotator.attach([render_product])

FRAME_DIR = OUTPUT / "frames"
FRAME_DIR.mkdir(parents=True, exist_ok=True)
frame_index = 0


# A slow global float keeps the camera alive without reading as camera shake,
# and keeps the real-time renderer from accumulating a stale frame when only
# the seven-segment digits change between shots.
FLOAT_PERIOD_S = 34.0


def camera_float(amplitude: float) -> np.ndarray:
    phase = 2.0 * math.pi * (frame_index / FPS) / FLOAT_PERIOD_S
    return np.array([amplitude * math.sin(phase), 0.0, 0.35 * amplitude * math.cos(phase)])


def smoothstep(t: float) -> float:
    t = float(np.clip(t, 0.0, 1.0))
    return t * t * (3.0 - 2.0 * t)


def render(eye, target, focal: float) -> Image.Image:
    camera.GetFocalLengthAttr().Set(float(focal))
    set_camera_view(eye=np.asarray(eye, dtype=float), target=np.asarray(target, dtype=float), camera_prim_path="/World/ReviewCamera")
    rep.orchestrator.step(rt_subframes=SUBFRAMES, delta_time=0.0)
    return Image.fromarray(np.asarray(annotator.get_data())[:, :, :3])


def compose(scene_image: Image.Image, panel: Image.Image | None, caption: tuple[str, str] | None = None) -> None:
    global frame_index
    if STYLE == "clean":
        scene_image.save(FRAME_DIR / f"{frame_index:05d}.jpg", quality=90, optimize=True)
        frame_index += 1
        return
    canvas = Image.new("RGB", (PANEL_WIDTH + SCENE_WIDTH, SCENE_HEIGHT), PANEL_BG)
    canvas.paste(panel, (0, 0))
    canvas.paste(scene_image, (PANEL_WIDTH, 0))
    if caption is not None:
        draw = ImageDraw.Draw(canvas, "RGBA")
        title, subtitle = caption
        box_top = SCENE_HEIGHT - 108
        draw.rectangle((PANEL_WIDTH, box_top, PANEL_WIDTH + SCENE_WIDTH, SCENE_HEIGHT), fill=(8, 12, 14, 190))
        draw.text((PANEL_WIDTH + 34, box_top + 24), title, font=FONTS["caption"], fill=INK)
        draw.text((PANEL_WIDTH + 34, box_top + 62), subtitle, font=FONTS["caption_small"], fill=DIM)
    canvas.save(FRAME_DIR / f"{frame_index:05d}.jpg", quality=88, optimize=True)
    frame_index += 1


def draw_curve(draw: ImageDraw.ImageDraw, points, box, equivalence=None) -> None:
    x0, y0, x1, y1 = box
    draw.rectangle(box, fill=(11, 15, 17), outline=(46, 58, 62))
    v_max = max(12.0, max((point[0] for point in points), default=12.0) * 1.15)
    for ph in (0, 7, 14):
        y = y1 - (y1 - y0) * ph / 14.0
        draw.line((x0, y, x1, y), fill=(38, 48, 52))
        draw.text((x0 + 4, y - 12), f"pH {ph}", font=FONTS["small"], fill=DIM)
    if equivalence:
        for volume in equivalence:
            x = x0 + (x1 - x0) * min(volume, v_max) / v_max
            draw.line((x, y0, x, y1), fill=(70, 62, 46))
    if len(points) > 1:
        scaled = [
            (x0 + (x1 - x0) * min(v, v_max) / v_max, y1 - (y1 - y0) * ph / 14.0)
            for v, ph in points
        ]
        draw.line(scaled, fill=ACCENT, width=2)
        draw.ellipse((scaled[-1][0] - 3, scaled[-1][1] - 3, scaled[-1][0] + 3, scaled[-1][1] + 3), fill=INK)
    draw.text((x1 - 62, y1 - 16), f"{v_max:.0f} mL", font=FONTS["small"], fill=DIM)


def panel_image(section: str, calls, reading, points, note: str = "") -> Image.Image | None:
    """Fixed-slot panel so the curve and readings never drift off the frame."""

    if STYLE == "clean":
        return None
    panel = Image.new("RGB", (PANEL_WIDTH, SCENE_HEIGHT), PANEL_BG)
    draw = ImageDraw.Draw(panel)
    draw.line((PANEL_WIDTH - 1, 0, PANEL_WIDTH - 1, SCENE_HEIGHT), fill=(40, 50, 54))
    draw.text((22, 26), "AI4S-Experimenter", font=FONTS["title"], fill=INK)
    draw.text((22, 52), f"titration  ·  {DIFFICULTY}  ·  seed {SEED}", font=FONTS["small"], fill=DIM)
    draw.line((22, 76, PANEL_WIDTH - 22, 76), fill=(40, 50, 54))
    draw.text((22, 88), section.upper(), font=FONTS["label"], fill=BLUE)

    if calls is not None:
        draw.text((22, 120), "TOOL TRAJECTORY", font=FONTS["label"], fill=DIM)
        for offset, row in enumerate(calls[-12:]):
            colour = INK if row["success"] else (232, 120, 110)
            draw.text((22, 144 + offset * 20), f"{row['index']:>3} {row['label']}", font=FONTS["body"], fill=colour)
    if reading is not None:
        draw.text((22, 404), "INSTRUMENT READINGS", font=FONTS["label"], fill=DIM)
        for offset, (label, value) in enumerate(reading):
            draw.text((22, 430 + offset * 26), label, font=FONTS["small"], fill=DIM)
            draw.text((150, 426 + offset * 26), value, font=FONTS["mono"], fill=INK)
    if points is not None:
        draw.text((22, 566), "TITRATION CURVE (read from the meter)", font=FONTS["small"], fill=DIM)
        draw_curve(draw, points, (22, 586, PANEL_WIDTH - 22, 700), equivalence=truth["equivalence_volumes_ml"])
    elif note:
        for offset, line in enumerate(note.split("\n")):
            draw.text((22, 586 + offset * 18), line, font=FONTS["small"], fill=DIM)
    return panel


# ---------------------------------------------------------------------------
# Part 1: apparatus tour.

BENCH_Z = A.BENCH_ORIGIN[2]
TOUR = [
    (
        (0.62, -0.95, BENCH_Z + 0.62), (0.03, 0.10, BENCH_Z + 0.30), 18.147,
        ("Titration bench", "Isaac Sim 5.0 · assets generated at real laboratory dimensions"),
    ),
    (
        (-0.10, -0.42, BENCH_Z + A.BURETTE_50_Z + 0.30), (A.BURETTE_AXIS[0], A.BURETTE_AXIS[1], BENCH_Z + A.BURETTE_50_Z + 0.24), 26.0,
        ("50 mL Class A burette", "10.8 mm bore · 0.1 mL enamel scale · Schellbach stripe · PTFE stopcock"),
    ),
    (
        (A.BURETTE_AXIS[0], A.BURETTE_AXIS[1] - 0.13, BENCH_Z + A.BURETTE_0_Z - 0.10), (A.BURETTE_AXIS[0], A.BURETTE_AXIS[1], BENCH_Z + A.BURETTE_0_Z - 0.10), 18.147,
        ("Reading the meniscus", "the visual track returns this camera; read the lowest point to 0.01 mL"),
    ),
    (
        (-0.08, -0.16, BENCH_Z + A.STOPCOCK_Z + 0.035), (A.BURETTE_AXIS[0], A.BURETTE_AXIS[1], BENCH_Z + A.STOPCOCK_Z - 0.01), 30.0,
        ("PTFE stopcock", "delivery is not exact: the agent must read the burette, not trust the request"),
    ),
    (
        (0.04, -0.30, BENCH_Z + A.PLATE_TOP + 0.10), (0.0, A.BEAKER_CENTER[1], BENCH_Z + A.PLATE_TOP + 0.03), 21.0,
        ("250 mL beaker on the stirrer", "pour spout · printed graduations · PTFE stir bar · white ceramic top"),
    ),
    (
        (0.33, -0.22, BENCH_Z + 0.24), (A.PH_METER_CENTER[0], A.PH_METER_CENTER[1] + 0.02, BENCH_Z + 0.10), 24.0,
        ("Bench pH meter", "four seven-segment digits driven by the hidden charge balance"),
    ),
    (
        (0.10, -0.26, BENCH_Z + A.LIQUID_BOTTOM + 0.16), (A.ELECTRODE_XY[0], A.ELECTRODE_XY[1], BENCH_Z + A.LIQUID_BOTTOM + 0.06), 30.0,
        ("Combination glass electrode", "glass bulb · KCl reference · swing-arm holder · BNC cable"),
    ),
    (
        (-0.28, -0.60, BENCH_Z + 0.34), (-0.26, 0.22, BENCH_Z + 0.12), 20.0,
        ("Reagents", "0.1000 mol/L NaOH · unknown acid · three indicators · wash bottle · 25 mL pipette"),
    ),
]

scene.sync(
    {
        "has_sample": True,
        "sample_id": 0,
        "addition": 0,
        "burette_level_ml": 1.4,
        "beaker_volume_ml": 92.0,
        "ph_display": 4.21,
        "indicator": "phenolphthalein",
        "solution_rgb": [0.93, 0.96, 0.98],
        "solution_strength": 0.0,
        "last_requested_ml": 0.0,
    }
)
tour_panel = panel_image(
    "Part 1 — apparatus",
    None,
    [("Burette", "01.40 mL"), ("pH meter", "4.21 pH"), ("Beaker", "92 mL")],
    None,
    note="Authored USD assets, two material profiles:\nreal-time (streamed studio) and path traced.",
)
frames_per_pose = max(6, int(TOUR_SECONDS * FPS / len(TOUR)))
started = time.time()
for index, (eye, target, focal, caption) in enumerate(TOUR):
    previous = TOUR[index - 1] if index else TOUR[0]
    for step in range(frames_per_pose):
        blend = smoothstep(step / max(1, frames_per_pose * 0.42))
        eye_now = np.asarray(previous[0]) + (np.asarray(eye) - np.asarray(previous[0])) * blend
        target_now = np.asarray(previous[1]) + (np.asarray(target) - np.asarray(previous[1])) * blend
        focal_now = previous[2] + (focal - previous[2]) * blend
        eye_now = eye_now + camera_float(0.012)
        bench.set_stir_angle(bench._stir_angle + 9.0)
        compose(render(eye_now, target_now, focal_now), tour_panel, caption)
print(f"[titration-demo] tour rendered: {frame_index} frames in {time.time() - started:.1f}s", flush=True)

# ---------------------------------------------------------------------------
# Part 2: replay of the recorded episode.


def episode_camera(row, phase: float):
    """Pick the instrument view that this tool call would return."""

    name = row["name"]
    state = row["scene_state"]
    level = float(state.get("burette_level_ml") or 0.0)
    if name == "add_titrant":
        requested = float(row["arguments"].get("volume_ml") or 0.0)
        if requested <= 0.3:
            eye, target = bench.camera_view("burette")
            return eye, target, 18.147
        eye = [0.16, -0.36, BENCH_Z + 0.33]
        target = [0.115, 0.07, BENCH_Z + 0.135]
        return eye, target, 24.0
    if name == "add_indicator":
        eye, target = bench.camera_view("beaker")
        return eye, target, 18.147
    if name == "prepare_sample":
        return [0.50, -0.70, BENCH_Z + 0.52], [0.02, 0.10, BENCH_Z + 0.26], 20.0
    if name == "submit":
        return [0.24, -0.46, BENCH_Z + 0.34], [0.10, 0.06, BENCH_Z + 0.16], 22.0
    return [0.42, -0.62, BENCH_Z + 0.45], [0.03, 0.10, BENCH_Z + 0.24], 20.0


def call_label(row) -> str:
    name = row["name"]
    if name == "add_titrant":
        return f"add_titrant({row['arguments'].get('volume_ml')} mL)"
    if name == "add_indicator":
        return f"add_indicator({row['arguments'].get('indicator')})"
    if name == "state_hypothesis":
        return "state_hypothesis(...)"
    if name == "submit":
        return "submit(model, c, pKa, Veq)"
    return f"{name}()"


frames_per_call = max(3, int(RUN_SECONDS * FPS / max(1, len(timeline))))
calls: list[dict] = []
points: list[tuple[float, float]] = []
started = time.time()
for index, row in enumerate(timeline, start=1):
    scene.sync(row["scene_state"])
    calls.append({"index": index, "label": call_label(row), "success": row["success"]})
    reading = row["reading"]
    if reading is not None and row["name"] == "add_titrant":
        points.append((reading["delivered_ml"], reading["ph"]))
    readings = [
        ("Burette", f"{reading['burette_ml']:05.2f} mL" if reading else "--.-- mL"),
        ("Delivered", f"{reading['delivered_ml']:05.2f} mL" if reading else "--.-- mL"),
        ("pH meter", f"{reading['ph']:5.2f}" if reading else "--.--"),
        ("Solution", (reading["colour"] if reading else "-")),
        ("Sample", f"#{row['sample_id']}" if row["sample_id"] is not None else "-"),
    ]
    panel = panel_image(f"Part 2 — episode replay  ({index}/{len(timeline)})", calls, readings, points)
    eye, target, focal = episode_camera(row, 0.0)
    for step in range(frames_per_call):
        bench.set_stir_angle(bench._stir_angle + 13.0)
        if row["name"] == "add_titrant":
            bench.set_drop((step / frames_per_call) % 1.0, float(row["scene_state"].get("beaker_volume_ml") or 95.0))
        # Close-ups float by millimetres, wide shots by a couple of centimetres.
        amplitude = 0.0035 if focal >= 24.0 else 0.018
        compose(render(np.asarray(eye) + camera_float(amplitude), target, focal), panel)
    bench.set_drop(None)
print(f"[titration-demo] episode rendered: {frame_index} frames in {time.time() - started:.1f}s", flush=True)

# ---------------------------------------------------------------------------
# Part 3: the evaluator's verdict.

final_state = timeline[-1]["scene_state"]
scene.sync(final_state)
result_eye = [0.30, -0.52, BENCH_Z + 0.38]
result_target = [0.08, 0.07, BENCH_Z + 0.18]
result_scene = render(result_eye, result_target, 21.0)
components = evaluation["score_components"]
verdict_rows = [
    ("acid system", f"{answer['model_family']}", f"truth {truth['model_family']}"),
    ("concentration", f"{answer['acid_concentration_M']:.4f} M", f"truth {truth['acid_concentration_M']:.4f} M"),
    (
        "equivalence",
        ", ".join(f"{value:.2f}" for value in answer["equivalence_volumes_ml"]) + " mL",
        "truth " + ", ".join(f"{value:.2f}" for value in truth["equivalence_volumes_ml"]) + " mL",
    ),
    ("indicator", answer["recommended_indicator"], "accepted " + "/".join(truth["acceptable_indicators"])),
]
if truth["pka_values"]:
    verdict_rows.insert(
        2,
        (
            "pKa",
            ", ".join(f"{value:.2f}" for value in answer["pka_values"]),
            "truth " + ", ".join(f"{value:.2f}" for value in truth["pka_values"]),
        ),
    )

result_panel = panel_image(
    "Part 3 — evaluation",
    calls,
    [
        ("Score", f"{evaluation['score'] * 100:5.1f}"),
        ("Verdict", "PASSED" if evaluation["passed"] else "FAILED"),
        ("Tool calls", f"{evaluation['details']['tool_call_count']}"),
        ("Samples", f"{len(lab.samples)}"),
    ],
    points,

)
result_frames = int(RESULT_SECONDS * FPS)
for step in range(result_frames):
    frame = result_scene.copy()
    if STYLE == "clean":
        # A slow pull-back on the finished, pink solution closes the take.
        blend = step / max(1, result_frames - 1)
        eye = np.asarray(result_eye) + np.array([0.12, -0.20, 0.06]) * smoothstep(blend)
        bench.set_stir_angle(bench._stir_angle + 11.0)
        compose(render(eye, result_target, 21.0 - 2.0 * smoothstep(blend)), None)
        continue
    draw = ImageDraw.Draw(frame, "RGBA")
    reveal = smoothstep(step / (result_frames * 0.35))
    box_height = int(340 * reveal)
    if box_height > 40:
        draw.rectangle((60, 60, SCENE_WIDTH - 60, 60 + box_height), fill=(8, 12, 14, 214), outline=(64, 80, 86))
        draw.text((92, 88), "EVALUATION", font=FONTS["label"], fill=BLUE)
        draw.text((92, 110), f"{evaluation['score'] * 100:.1f} / 100   ·   {'PASSED' if evaluation['passed'] else 'FAILED'}", font=FONTS["caption"], fill=INK)
        y = 156
        for label, submitted, reference in verdict_rows:
            if y + 26 > 60 + box_height:
                break
            draw.text((92, y), label, font=FONTS["small"], fill=DIM)
            draw.text((230, y - 3), submitted, font=FONTS["mono"], fill=INK)
            draw.text((520, y), reference, font=FONTS["small"], fill=DIM)
            y += 28
        y += 8
        for key, value in components.items():
            if y + 20 > 60 + box_height:
                break
            draw.text((92, y), key.replace("_", " "), font=FONTS["small"], fill=DIM)
            bar_width = int(240 * float(value))
            draw.rectangle((300, y + 3, 540, y + 11), fill=(32, 40, 44))
            draw.rectangle((300, y + 3, 300 + bar_width, y + 11), fill=BLUE)
            draw.text((556, y), f"{float(value) * 100:.0f}%", font=FONTS["small"], fill=INK)
            y += 22
    compose(frame, result_panel)

manifest = {
    "seed": SEED,
    "difficulty": DIFFICULTY,
    "fps": FPS,
    "frames": frame_index,
    "tool_calls": len(timeline),
    "evaluation": evaluation,
    "timeline": [
        {
            "index": index,
            "name": row["name"],
            "arguments": row["arguments"],
            "success": row["success"],
            "sample_id": row["sample_id"],
            "reading": row["reading"],
        }
        for index, row in enumerate(timeline, start=1)
    ],
}
(OUTPUT / "demo_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False, default=float))
print(f"[titration-demo] wrote {frame_index} frames and demo_manifest.json", flush=True)
rep.orchestrator.wait_until_complete()
simulation_app.close()
