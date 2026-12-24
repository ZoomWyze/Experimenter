#!/usr/bin/env python3
"""Drive a task's Isaac scene the way Agent Studio does, and keep the captured frames.

``plan`` runs the task's visual lab with its reference agent and records one Isaac command per
tool call: the private scene state plus the lab's own capture request, exactly as
``phybench.studio.server`` would send them. It needs the task's Python dependencies.

``drive`` posts those commands to an Isaac Studio runtime's control port and reports every
capture. It uses only the standard library, so it runs on the host next to the container.

    PYTHONPATH=src python3 tools/tasks/scene_check.py plan buffer_prep --out commands.json
    python3 tools/tasks/scene_check.py drive commands.json --control http://127.0.0.1:49130/command
"""

from __future__ import annotations

import argparse
import functools
from types import MethodType
import json
import os
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_CAPTURE_ROOT = "/workspace/phybench/runs/studio"
# The Isaac runtime's own limit for one capture (PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S).
CAPTURE_TIMEOUT_S = float(os.environ.get("PHYBENCH_STUDIO_CONTROL_CAPTURE_TIMEOUT_S", "300"))


def plan(
    task_id: str,
    *,
    seed: int,
    difficulty: str | None,
    run_name: str,
    capture_root: str,
    max_captures: int,
    extra_views: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    from phybench.robot_free.plugins import get_robot_free_plugin
    from phybench.studio.catalog import get_task_config

    plugin = get_robot_free_plugin(task_id)
    factory = plugin.create_visual_lab or plugin.create_lab
    tool_names = [tool["name"] for tool in get_task_config(task_id).tools]
    commands: list[dict[str, Any]] = []
    captured = 0
    with tempfile.TemporaryDirectory() as directory:
        kwargs = {"seed": seed, "output_dir": directory}
        if difficulty:
            kwargs["difficulty"] = difficulty
        lab = factory(**kwargs)
        commands.append({"type": "switch_task", "task": task_id, "session_id": run_name, "seed": seed, "scene_state": lab.scene_state()})

        def wrap(name: str, method):
            @functools.wraps(getattr(method, '__func__', method))
            def call(_owner, *args, **kwargs):
                nonlocal captured
                result = method(*args, **kwargs)
                if captured >= max_captures:
                    return result
                arguments = dict(kwargs)
                if args:
                    arguments["_positional"] = list(args)
                command = {
                    "type": "tool",
                    "task": task_id,
                    "session_id": run_name,
                    "name": name,
                    "arguments": arguments,
                    "result": result,
                    "scene_state": lab.scene_state(),
                }
                spec = lab.capture_request(name, arguments, result) if hasattr(lab, "capture_request") else None
                if isinstance(spec, dict) and result.get("success"):
                    captured += 1
                    tag = "".join(char for char in str(spec.get("tag") or name) if char.isalnum() or char in "_.-")[:48]
                    command["capture"] = {
                        "view": str(spec.get("view") or "overview"),
                        "path": f"{capture_root}/{run_name}/{captured:03d}-{tag}.png",
                        "capture_mode": str(spec.get("capture_mode") or "single"),
                        "frame_count": int(spec.get("frame_count") or 24),
                        "fps": int(spec.get("fps") or 30),
                    }
                    if spec.get("views"):
                        command["capture"]["views"] = [str(view) for view in spec["views"]]
                commands.append(command)
                return result

            # The broker uses both the signature and __self__ to translate the
            # public review. Preserve the bound method while intercepting it.
            return MethodType(call, lab)

        for name in tool_names:
            method = getattr(lab, name, None)
            if callable(method):
                setattr(lab, name, wrap(name, method))
        try:
            plugin.reference_solve(lab)
        except NotImplementedError as exc:
            # A new task can look at its bench before its reference agent exists: the views below
            # then show the state the reference run reached, usually the start state.
            extra_views = extra_views or ("overview",)
            print(f"{task_id}: stopped early ({exc}); capturing only {', '.join(extra_views)}")
        # Extra stills of the final state, e.g. an overview to check the whole bench layout.
        for index, view in enumerate(extra_views, start=1):
            commands.append({
                "type": "tool", "task": task_id, "session_id": run_name, "name": "observe",
                "arguments": {"view": view}, "result": {"success": True}, "scene_state": lab.scene_state(),
                "capture": {"view": view, "path": f"{capture_root}/{run_name}/view{index:02d}-{view}.png", "capture_mode": "single"},
            })
    return commands


def _request(url: str, value: dict[str, Any] | None = None, timeout: float = 90.0) -> dict[str, Any]:
    data = None if value is None else json.dumps(value).encode()
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        return {"accepted": False, "error": f"HTTP {exc.code}: {exc.read().decode(errors='replace')[:300]}"}


def drive(commands: list[dict[str, Any]], *, control_url: str, ready_timeout_s: float) -> int:
    health_url = control_url.rsplit("/", 1)[0] + "/health"
    deadline = time.monotonic() + ready_timeout_s
    while True:
        try:
            health = _request(health_url, timeout=5.0)
            if health.get("ready") is True:
                break
        except OSError:
            pass
        if time.monotonic() > deadline:
            print(f"Isaac control at {health_url} did not become ready")
            return 2
        time.sleep(5.0)
    failures = 0
    for index, command in enumerate(commands):
        response = _request(control_url, command, timeout=CAPTURE_TIMEOUT_S + 15.0 if "capture" in command else 10.0)
        ok = bool(response.get("accepted"))
        line = f"[{index:02d}] {command['type']:<11} {command.get('name', ''):<16} accepted={ok}"
        if "capture" in command:
            observation = response.get("observation") or {}
            frames = observation.get("frames") or ([{"view": observation.get("camera"), "image_path": observation.get("image_path")}] if observation else [])
            line += "  " + ", ".join(f"{frame.get('view')}→{Path(str(frame.get('image_path'))).name}" for frame in frames)
        if not ok:
            failures += 1
            line += f"  error={response.get('error')}"
        print(line, flush=True)
    print(f"{len(commands)} commands, {failures} failed")
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    p_plan = sub.add_parser("plan")
    p_plan.add_argument("task")
    p_plan.add_argument("--seed", type=int, default=0)
    p_plan.add_argument("--difficulty", default="L1")
    p_plan.add_argument("--run-name", default=None)
    p_plan.add_argument("--capture-root", default=DEFAULT_CAPTURE_ROOT)
    p_plan.add_argument("--max-captures", type=int, default=6)
    p_plan.add_argument("--views", default="", help="comma-separated extra camera views captured after the reference run")
    p_plan.add_argument("--out", type=Path, required=True)
    p_drive = sub.add_parser("drive")
    p_drive.add_argument("commands", type=Path)
    p_drive.add_argument("--control", default="http://127.0.0.1:49120/command")
    p_drive.add_argument("--ready-timeout", type=float, default=600.0)
    args = parser.parse_args()
    if args.mode == "plan":
        run_name = args.run_name or f"scene-check-{args.task}-{args.difficulty or 'default'}-s{args.seed}"
        commands = plan(
            args.task,
            seed=args.seed,
            difficulty=args.difficulty or None,
            run_name=run_name,
            capture_root=args.capture_root,
            max_captures=args.max_captures,
            extra_views=tuple(view for view in args.views.split(",") if view),
        )
        args.out.write_text(json.dumps(commands, indent=1, allow_nan=False))
        print(f"{len(commands)} commands, {sum('capture' in c for c in commands)} captures -> {args.out}")
        return 0
    return drive(json.loads(args.commands.read_text()), control_url=args.control, ready_timeout_s=args.ready_timeout)


if __name__ == "__main__":
    raise SystemExit(main())
