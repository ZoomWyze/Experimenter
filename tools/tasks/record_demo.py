#!/usr/bin/env python3
"""Record one complete reference run of an experiment as an annotated video.

No model is involved: the task's scripted reference agent calls the visual-track tools, the
Isaac Studio runtime renders the bench after every call, and each video frame shows the main
camera, the instrument close-ups the agent receives, and the running tool-call log.

``plan``    runs the visual lab with the reference agent and writes ``storyboard.json``: per tool
            call the arguments, the model-visible result, and the Isaac command (private scene
            state plus the cameras to capture). Needs the task's Python dependencies.
``drive``   posts the storyboard to an Isaac Studio runtime and writes ``frames.json`` with where
            every frame landed. Standard library only, so it runs on the host.
``compose`` lays the frames out and encodes an MP4 with ffmpeg. Needs Pillow; run it in the
            Isaac image so the text renders the same everywhere.

    PYTHONPATH=src python3 tools/tasks/record_demo.py plan titration --workdir runs/demos/titration
    python3 tools/tasks/record_demo.py drive runs/demos/titration --control http://127.0.0.1:49130/command
    python3 tools/tasks/record_demo.py compose runs/demos/titration --out videos/l1/titration.mp4
"""

from __future__ import annotations

import argparse
import functools
import importlib
import inspect
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scene_check import _request  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTAINER_ROOT = "/workspace/phybench"
CAPTURE_DIR = "runs/studio"
MAX_SEQUENCE_CHUNK = 60


def demo_shots(task_id: str) -> dict[str, Any]:
    """Cameras captured after a tool call when the agent's own capture request does not show the
    measurement (reference agents read privileged values instead of asking for images).

    Each task declares them as ``DEMO_SHOTS`` in its ``robot_free.py``, keyed by tool name:

    - a tuple or list of view names: still views after the call;
    - a dict, a replayed motion sequence: ``view`` (camera), ``fps`` (capture rate), ``play_fps``
      (playback rate in the video) and ``seconds`` (length, or ``"trajectory"`` for the last value
      of ``scene_state()["trajectory_t_s"]`` plus 0.1 s). The scene needs the replay hooks.
    """

    module = importlib.import_module(f"phybench.tasks.{task_id}.robot_free")
    return dict(getattr(module, "DEMO_SHOTS", {}))


# Seconds each still step stays on screen.
HOLD_S = {"default": 1.5, "repeat": 0.9, "privileged": 0.6, "state_hypothesis": 3.0, "submit": 6.0, "intro": 2.5}


# ---------------------------------------------------------------------------
# plan


def _bind(method, args, kwargs, *, defaults: bool = False) -> dict[str, Any]:
    try:
        bound = inspect.signature(method).bind(*args, **kwargs)
    except TypeError:
        return {**kwargs, **({"_positional": list(args)} if args else {})}
    if defaults:
        bound.apply_defaults()
    return dict(bound.arguments)


def _jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, default=lambda item: item.tolist() if hasattr(item, "tolist") else str(item)))


def _capture(path: str, view: str, **extra) -> dict[str, Any]:
    return {"view": view, "path": f"{CONTAINER_ROOT}/{path}", **extra}


def plan(task_id: str, *, seed: int, difficulty: str, workdir: Path) -> dict[str, Any]:
    from phybench.robot_free.plugins import get_robot_free_plugin
    from phybench.studio.catalog import get_task_config
    from phybench.tasks import get_task

    plugin = get_robot_free_plugin(task_id)
    tool_names = [tool["name"] for tool in get_task_config(task_id).tools]
    run_name = f"demo-{task_id}-{difficulty}-s{seed}"
    capture_dir = f"{CAPTURE_DIR}/{run_name}"
    lab_dir = workdir / "lab"
    if lab_dir.exists():
        shutil.rmtree(lab_dir)
    lab = plugin.create_visual_lab(seed=seed, output_dir=lab_dir, difficulty=difficulty)
    shots = demo_shots(task_id)
    steps: list[dict[str, Any]] = []
    calls = 0
    checkpoint = 0
    base = {"task": task_id, "session_id": run_name}
    intro = {
        "type": "switch_task", **base, "seed": seed, "scene_state": _jsonable(lab.scene_state()),
        "capture": _capture(f"{capture_dir}/000-intro.png", "overview", capture_mode="single"),
    }

    def stills(index: int, name: str, views: tuple[str, ...]) -> dict[str, Any]:
        return _capture(f"{capture_dir}/{index:03d}-{name}.png", "views", capture_mode="views", views=["overview", *views])

    def flush_privileged() -> None:
        """Log calls the reference made outside the visual tool list (privileged reads)."""

        nonlocal checkpoint
        rows = lab.transcript
        results = {row["sequence"]: row for row in rows if row.get("type") == "tool_result"}
        for row in rows[checkpoint:]:
            if row.get("type") != "tool_call" or row["name"] in tool_names:
                continue
            outcome = results.get(row["sequence"] + 1, {})
            steps.append({
                "index": len(steps) + 1,
                "name": row["name"],
                "arguments": _jsonable(row.get("arguments") or {}),
                "success": bool(outcome.get("success")),
                "message": str(outcome.get("message") or ""),
                "observation": _jsonable(outcome.get("observation") if isinstance(outcome.get("observation"), dict) else {}),
                "privileged": True,
                "sequence": None,
                "lab_images": [],
                "view_source": None,
                "commands": [],
            })
        checkpoint = len(rows)

    def record(name: str, method):
        @functools.wraps(method)
        def call(*args, **kwargs):
            nonlocal calls, checkpoint
            flush_privileged()
            arguments = _bind(method, args, kwargs)
            result = method(*args, **kwargs)
            checkpoint = len(lab.transcript)
            calls += 1
            # Capture paths number the visual tool calls only, so they stay stable.
            index = calls
            scene_state = _jsonable(lab.scene_state())
            commands: list[dict[str, Any]] = [
                {"type": "tool", **base, "name": name, "arguments": _jsonable(arguments), "result": _jsonable(result), "scene_state": scene_state}
            ]
            sequence = None
            view_source = None
            shot = shots.get(name)
            if result.get("success") and name not in {"state_hypothesis", "submit"}:
                views: tuple[str, ...] = ()
                if isinstance(shot, dict):
                    sequence = dict(shot)
                    view_source = "recorder"
                    if sequence["seconds"] == "trajectory":
                        sequence["seconds"] = float(scene_state["trajectory_t_s"][-1]) + 0.1
                elif isinstance(shot, (list, tuple)):
                    views = tuple(shot)
                    view_source = "recorder"
                elif shot is not None:
                    raise TypeError(f"{task_id} DEMO_SHOTS[{name!r}] must be a dict or a list of views")
                else:
                    # The images a visual-track agent receives after this call in Agent Studio.
                    # Defaults are bound so the request matches what the tool actually did.
                    full = _bind(method, args, kwargs, defaults=True)
                    spec = lab.capture_request(name, full, result) if hasattr(lab, "capture_request") else None
                    if isinstance(spec, dict):
                        views = tuple(spec.get("views") or [spec.get("view") or "overview"])
                        view_source = "agent"
                views = tuple(view for view in views if view != "overview")
                if sequence:
                    total = max(1, math.ceil(sequence["seconds"] * sequence["fps"]))
                    for chunk, start in enumerate(range(0, total, MAX_SEQUENCE_CHUNK)):
                        capture = _capture(
                            f"{capture_dir}/{index:03d}-{name}-seq{chunk}.png", sequence["view"], capture_mode="sequence",
                            frame_count=min(MAX_SEQUENCE_CHUNK, total - start), fps=sequence["fps"], start_s=start / sequence["fps"],
                        )
                        if chunk == 0:
                            commands[0]["capture"] = capture
                        else:
                            # Capture-only command: an unsuccessful result leaves the scene untouched.
                            commands.append({"type": "tool", **base, "name": "_capture", "arguments": {}, "result": {"success": False}, "capture": capture})
                    commands.append({"type": "tool", **base, "name": "_capture", "arguments": {}, "result": {"success": False}, "capture": stills(index, name, views)})
                else:
                    commands[0]["capture"] = stills(index, name, views)
            observation = result.get("observation") if isinstance(result.get("observation"), dict) else {}
            lab_images = []
            image_path = observation.get("image_path")
            if image_path and Path(image_path).is_file():
                resolved = Path(image_path).resolve()
                lab_images.append(str(resolved.relative_to(REPO_ROOT)) if resolved.is_relative_to(REPO_ROOT) else str(resolved))
            steps.append({
                "index": len(steps) + 1,
                "name": name,
                "arguments": _jsonable(arguments),
                "success": bool(result.get("success")),
                "message": str(result.get("message") or ""),
                "observation": _jsonable(observation),
                "privileged": False,
                "sequence": None if sequence is None else {"play_fps": sequence["play_fps"], "fps": sequence["fps"]},
                "lab_images": lab_images,
                "view_source": view_source,
                "commands": commands,
            })
            return result

        # The public dispatcher needs the owning lab and the original method
        # signature to validate and translate the final observation review.
        call.__self__ = lab
        return call

    for name in tool_names:
        method = getattr(lab, name, None)
        if callable(method):
            setattr(lab, name, record(name, method))
    plugin.reference_solve(lab)
    flush_privileged()
    evaluation = plugin.evaluate_episode(lab, lab.submitted_answer)
    spec = get_task(task_id)
    return {
        "task": task_id,
        "title": spec.title,
        "difficulty": difficulty,
        "seed": seed,
        "run_name": run_name,
        "intro": intro,
        "steps": steps,
        "evaluation": {
            "passed": bool(evaluation.get("passed")),
            "score": evaluation.get("score"),
            "failed_gates": evaluation.get("failed_gates", evaluation.get("failed_checks", [])),
        },
    }


# ---------------------------------------------------------------------------
# drive


def drive(workdir: Path, *, control_url: str, ready_timeout_s: float) -> int:
    storyboard = json.loads((workdir / "storyboard.json").read_text())
    health_url = control_url.rsplit("/", 1)[0] + "/health"
    deadline = time.monotonic() + ready_timeout_s
    while True:
        try:
            if _request(health_url, timeout=5.0).get("ready") is True:
                break
        except OSError:
            pass
        if time.monotonic() > deadline:
            print(f"Isaac control at {health_url} did not become ready")
            return 2
        time.sleep(5.0)
    frames: dict[str, list[dict[str, Any]]] = {}
    commands = [("intro", storyboard["intro"])] + [
        (f"{step['index']:03d} {step['name']}", command) for step in storyboard["steps"] for command in step["commands"]
    ]
    failures = 0
    for label, command in commands:
        # A replayed sequence takes several seconds per frame; the runtime must allow as much
        # (PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S).
        response = _request(control_url, command, timeout=1200.0 if "capture" in command else 10.0)
        if not response.get("accepted"):
            failures += 1
            print(f"{label}: FAILED {response.get('error')}", flush=True)
            continue
        if "capture" in command:
            observation = response.get("observation") or {}
            rows = []
            for frame in observation.get("frames") or []:
                path = str(frame.get("image_path"))
                rows.append({"view": frame.get("view") or observation.get("view"), "path": str(Path(path).relative_to(CONTAINER_ROOT))})
            frames[command["capture"]["path"]] = rows
            print(f"{label}: {len(rows)} frame(s)", flush=True)
    (workdir / "frames.json").write_text(json.dumps(frames, indent=1))
    print(f"{len(commands)} commands, {failures} failed")
    return 1 if failures else 0


# ---------------------------------------------------------------------------
# compose

WIDTH, HEIGHT = 1920, 1080
MAIN = (1280, 720)
INSET = (640, 360)
FONT_DIR = REPO_ROOT / "src/phybench/studio/static/vendor/fonts"
BACKGROUND = (12, 16, 22)
PANEL = (20, 26, 34)
TEXT = (226, 232, 240)
DIM = (128, 140, 156)
ACCENT = (96, 196, 255)
GOOD = (110, 214, 140)
BAD = (240, 110, 100)
PRIVILEGED = (236, 186, 92)
ASCII = {"→": "->", "°": " deg", "±": "+/-", "Δ": "d", "μ": "u", "θ": "theta", "ω": "omega", "≈": "~", "−": "-", "·": "-"}


def _ascii(text: str) -> str:
    for key, value in ASCII.items():
        text = text.replace(key, value)
    return text.encode("ascii", "replace").decode()


def _value(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.4g}"
    if isinstance(value, list) and len(value) <= 8 and all(isinstance(item, (str, int, float, bool)) for item in value):
        return "[" + ", ".join(item if isinstance(item, str) else _value(item) for item in value) + "]"
    if isinstance(value, list):
        inner = ", ".join(_value(item) for item in value[:3])
        return f"[{inner}{', ...' if len(value) > 3 else ''}]"
    if isinstance(value, dict):
        return "{...}"
    if isinstance(value, str) and len(value) > 40:
        return repr(value[:37] + "...")
    return repr(value) if isinstance(value, str) else str(value)


def _observation_text(step: dict[str, Any]) -> str:
    items = [(key, value) for key, value in step["observation"].items() if isinstance(value, (int, float, str)) and not isinstance(value, bool)]
    return _ascii(", ".join(f"{key}={_value(value)}" for key, value in items[:4]) or step["message"])


def _call_text(step: dict[str, Any]) -> str:
    arguments = ", ".join(f"{key}={_value(value)}" for key, value in step["arguments"].items() if key != "self")
    return _ascii(f"{step['name']}({arguments})")


class Composer:
    def __init__(self, storyboard: dict[str, Any], frames: dict[str, list[dict[str, Any]]], root: Path):
        from PIL import Image, ImageDraw, ImageFont

        self.Image, self.ImageDraw = Image, ImageDraw
        self.storyboard = storyboard
        self.frames = frames
        self.root = root
        self.mono = ImageFont.truetype(str(FONT_DIR / "KaTeX_Typewriter-Regular.ttf"), 21)
        self.sans = ImageFont.truetype(str(FONT_DIR / "KaTeX_SansSerif-Regular.ttf"), 22)
        self.bold = ImageFont.truetype(str(FONT_DIR / "KaTeX_SansSerif-Bold.ttf"), 26)
        self.small = ImageFont.truetype(str(FONT_DIR / "KaTeX_SansSerif-Regular.ttf"), 18)

    def _frames(self, command: dict[str, Any]) -> list[dict[str, Any]]:
        capture = command.get("capture")
        return self.frames.get(capture["path"], []) if capture else []

    def _open(self, relative: str, size: tuple[int, int]):
        from PIL import ImageStat

        # Storyboards may be planned on Windows and composed on Linux.
        portable = relative.replace("\\", "/")
        image = self.Image.open(self.root / portable).convert("RGB")
        if ImageStat.Stat(image.convert("L").resize((64, 36))).mean[0] < 3.0:
            raise RuntimeError(f"black capture {relative}; record this task again")
        image.thumbnail(size)
        canvas = self.Image.new("RGB", size, (0, 0, 0))
        canvas.paste(image, ((size[0] - image.width) // 2, (size[1] - image.height) // 2))
        return canvas

    def _wrap(self, text: str, font, width: int, max_lines: int) -> list[str]:
        words, lines, line = _ascii(text).split(), [], ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if self.ImageDraw.Draw(self.Image.new("RGB", (1, 1))).textlength(candidate, font=font) <= width:
                line = candidate
            else:
                lines.append(line)
                line = word
        lines.append(line)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1][: max(0, len(lines[-1]) - 3)] + "..."
        return lines

    def _fit(self, draw, text: str, font, width: int) -> str:
        if draw.textlength(text, font=font) <= width:
            return text
        while text and draw.textlength(text + "...", font=font) > width:
            text = text[:-1]
        return text + "..."

    def frame(self, upto: int, main_path: str, insets: list[tuple[str, str]], card: list[tuple[str, tuple]] | None, *, banner: str = ""):
        board = self.storyboard
        canvas = self.Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
        canvas.paste(self._open(main_path, MAIN), (0, 0))
        draw = self.ImageDraw.Draw(canvas)
        if banner:
            draw.rectangle((0, 0, MAIN[0], 40), fill=(0, 0, 0))
            draw.text((16, 8), _ascii(banner), font=self.small, fill=ACCENT)
        for slot, (label, path) in enumerate(insets[:3]):
            top = slot * INSET[1]
            canvas.paste(self._open(path, INSET), (MAIN[0], top))
            label = _ascii(label)
            draw.rectangle((MAIN[0], top, MAIN[0] + 20 + int(draw.textlength(label, font=self.small)), top + 30), fill=(0, 0, 0))
            draw.text((MAIN[0] + 10, top + 5), label, font=self.small, fill=ACCENT)
        if card is not None:
            top = len(insets[:3]) * INSET[1]
            draw.rectangle((MAIN[0], top, WIDTH, HEIGHT), fill=PANEL)
            y = top + 24
            for text, style in card:
                font, color = style
                for line in self._wrap(text, font, INSET[0] - 48, 14) if text else [""]:
                    if y > HEIGHT - 34:
                        break
                    draw.text((MAIN[0] + 24, y), line, font=font, fill=color)
                    y += 30 if font is not self.bold else 38
        # Tool-call log under the main camera.
        draw.rectangle((0, MAIN[1], MAIN[0], HEIGHT), fill=PANEL)
        header = f"AI4S-Experimenter  /  {board['title']}  /  {board['difficulty']}, seed {board['seed']}  /  visual track, scripted reference agent (no model)"
        draw.text((24, MAIN[1] + 14), self._fit(draw, _ascii(header), self.sans, MAIN[0] - 48), font=self.sans, fill=TEXT)
        steps = board["steps"][:upto]
        rows = steps[-8:]
        y = MAIN[1] + 54
        for step in rows:
            current = step is steps[-1] if steps else False
            marker = ">" if current else " "
            call = f"{marker} {step['index']:>3}  {_call_text(step)}"
            color = TEXT if current else DIM
            if step.get("privileged"):
                result = "privileged read, reference agent only: " + _observation_text(step)
                call_color = result_color = PRIVILEGED
            else:
                result = ("ok: " if step["success"] else "error: ") + _ascii(step["message"])
                call_color = ACCENT if current else color
                result_color = color if step["success"] else BAD
            draw.text((24, y), self._fit(draw, call, self.mono, 760), font=self.mono, fill=call_color)
            draw.text((800, y + 2), self._fit(draw, result, self.small, MAIN[0] - 824), font=self.small, fill=result_color)
            y += 36
        if not steps:
            draw.text((24, y), "  scene ready; no tool called yet", font=self.mono, fill=DIM)
        return canvas

    def card_for(self, step: dict[str, Any] | None, hypothesis: str) -> list[tuple[str, tuple]]:
        board = self.storyboard
        if step is not None and step["name"] == "submit":
            evaluation = board["evaluation"]
            verdict = "PASSED" if evaluation["passed"] else "FAILED"
            score = evaluation.get("score")
            card = [("Submitted result", (self.bold, TEXT))]
            for key, value in step["arguments"].items():
                if key in {"measurements", "readings", "reasoning", "evidence"} or isinstance(value, dict):
                    continue
                if isinstance(value, list) and not all(isinstance(item, (str, int, float, bool)) for item in value):
                    continue
                card.append((f"{key} = {_value(value)}", (self.small, TEXT)))
            card.append(("", (self.small, TEXT)))
            card.append((f"Evaluation: {verdict}" + (f"   score {float(score):.3f}" if isinstance(score, (int, float)) else ""), (self.bold, GOOD if evaluation["passed"] else BAD)))
            return card
        card = [("Hypothesis", (self.bold, TEXT)), (hypothesis or "(none stated yet)", (self.sans, TEXT))]
        if step is not None and step["observation"]:
            notes = {key: value for key, value in step["observation"].items() if key not in {"image_path", "mime_type"}}
            if notes and step.get("privileged"):
                card += [("", (self.small, TEXT)), ("Privileged reading (reference agent only)", (self.bold, PRIVILEGED)),
                         ("The scripted reference reads this value directly instead of the image; a model never receives it.", (self.small, DIM))]
                card += [(f"{key}: {_value(value)}", (self.small, PRIVILEGED)) for key, value in list(notes.items())[:8]]
            elif notes:
                card += [("", (self.small, TEXT)), ("Latest result (as the agent sees it)", (self.bold, TEXT))]
                card += [(f"{key}: {_value(value)}", (self.small, DIM)) for key, value in list(notes.items())[:8]]
        return card

    def render(self, out: Path, ffmpeg: str, *, fps: int = 15) -> dict[str, Any]:
        board = self.storyboard
        intro_frames = self._frames(board["intro"])
        if not intro_frames:
            raise RuntimeError("the intro capture is missing; run drive first")
        main_path = intro_frames[0]["path"]
        insets: list[tuple[str, str]] = []
        hypothesis = ""
        with tempfile.TemporaryDirectory() as directory:
            listing: list[str] = []
            durations: list[float] = []

            def emit(image, seconds: float) -> None:
                # Frames go straight to disk: a replayed motion is a few hundred 1080p frames.
                path = Path(directory) / f"{len(durations):05d}.png"
                image.save(path)
                listing.extend([f"file '{path}'", f"duration {seconds:.4f}"])
                durations.append(seconds)

            emit(self.frame(0, main_path, [], self.card_for(None, ""), banner="Experiment scene"), HOLD_S["intro"])
            previous = None
            for step in board["steps"]:
                if step["name"] == "state_hypothesis":
                    hypothesis = " / ".join(str(value) for value in step["arguments"].values())
                sequence_frames, still_views = [], []
                for command in step["commands"]:
                    rows = self._frames(command)
                    if command.get("capture", {}).get("capture_mode") == "sequence":
                        sequence_frames += rows
                    elif rows:
                        still_views = rows
                prefix = "agent view" if step.get("view_source") == "agent" else "camera"
                if sequence_frames:
                    play = 1.0 / float(step["sequence"]["play_fps"])
                    speed = step["sequence"]["fps"] / float(step["sequence"]["play_fps"])
                    banner = f"{step['name']}: replay of the hidden trajectory" + (f", {speed:.0f}x slow motion" if speed > 1.01 else ", real time")
                    for row in sequence_frames:
                        emit(self.frame(step["index"], row["path"], [], self.card_for(step, hypothesis), banner=banner), play)
                if still_views:
                    main_path = still_views[0]["path"]
                    insets = [(f"{prefix}: {row['view']}", row["path"]) for row in still_views[1:]]
                step_insets = list(insets) if still_views else []
                for relative in step["lab_images"]:
                    step_insets.append(("agent view: tool image", relative))
                card = None if len(step_insets) >= 3 else self.card_for(step, hypothesis)
                if step.get("privileged"):
                    hold = HOLD_S["privileged"]
                else:
                    hold = HOLD_S.get(step["name"]) or (HOLD_S["repeat"] if previous == step["name"] else HOLD_S["default"])
                emit(self.frame(step["index"], main_path, step_insets, card), hold)
                previous = step["name"]
            listing.append(listing[-2])
            (Path(directory) / "list.txt").write_text("\n".join(listing) + "\n")
            out.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(Path(directory) / "list.txt"),
                 "-vf", f"fps={fps},format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "26",
                 "-movflags", "+faststart", str(out)],
                check=True,
            )
        return {"video": str(out), "duration_s": round(sum(durations), 1), "frames_composed": len(durations), "bytes": out.stat().st_size}


# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    p_plan = sub.add_parser("plan")
    p_plan.add_argument("task")
    p_plan.add_argument("--seed", type=int, default=0)
    p_plan.add_argument("--difficulty", default="L1")
    p_plan.add_argument("--workdir", type=Path, required=True)
    p_drive = sub.add_parser("drive")
    p_drive.add_argument("workdir", type=Path)
    p_drive.add_argument("--control", default="http://127.0.0.1:49120/command")
    p_drive.add_argument("--ready-timeout", type=float, default=900.0)
    p_compose = sub.add_parser("compose")
    p_compose.add_argument("workdir", type=Path)
    p_compose.add_argument("--out", type=Path, required=True)
    p_compose.add_argument("--root", type=Path, default=REPO_ROOT)
    p_compose.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    if args.mode == "plan":
        workdir = args.workdir.resolve()
        workdir.mkdir(parents=True, exist_ok=True)
        storyboard = plan(args.task, seed=args.seed, difficulty=args.difficulty, workdir=workdir)
        (workdir / "storyboard.json").write_text(json.dumps(storyboard, indent=1))
        captures = sum("capture" in command for step in storyboard["steps"] for command in step["commands"]) + 1
        print(f"{args.task}: {len(storyboard['steps'])} tool calls, {captures} captures, evaluation {storyboard['evaluation']}")
        return 0 if storyboard["evaluation"]["passed"] else 1
    if args.mode == "drive":
        return drive(args.workdir, control_url=args.control, ready_timeout_s=args.ready_timeout)
    storyboard = json.loads((args.workdir / "storyboard.json").read_text())
    frames = json.loads((args.workdir / "frames.json").read_text())
    summary = Composer(storyboard, frames, args.root).render(args.out, args.ffmpeg)
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
