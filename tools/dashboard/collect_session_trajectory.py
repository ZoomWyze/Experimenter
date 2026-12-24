#!/usr/bin/env python3
"""Export one Agent Studio session as a step-by-step tool-call record.

``trajectory.jsonl`` keeps the full studio event stream.  This tool pairs every
tool call with its result, the public decision summary the model had to write,
the images that entered the model for that call, and the evaluator's verdict,
so a reviewer can follow exactly what was asked and what came back.

    python3 tools/dashboard/collect_session_trajectory.py \
        --session ~/phybench/runs/studio/<session> --out detail.json \
        --frames-out site/frames --frame-width 1100
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def _load(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}


def export_frames(paths: list[str], session: Path, destination: Path, width: int) -> list[str]:
    """Copy referenced captures next to the report as web-sized JPEGs."""

    from PIL import Image

    destination.mkdir(parents=True, exist_ok=True)
    exported = []
    for raw in paths:
        name = Path(raw).name
        source = session / "frames" / name
        if not source.is_file():
            continue
        target = destination / (Path(name).stem + ".jpg")
        if not target.is_file():
            with Image.open(source) as image:
                image = image.convert("RGB")
                if image.width > width:
                    image = image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)
                image.save(target, quality=84, optimize=True, progressive=True)
        exported.append(target.name)
    return exported


def collect(session: Path, *, frames_out: Path | None, frame_width: int) -> dict[str, Any]:
    events = _read_jsonl(session / "trajectory.jsonl")
    result = _load(session / "result.json")
    manifest = _load(session / "trajectory_manifest.json")
    agent_input = _load(session / "agent_input.json")
    episode = _load(session / "full_result.json")

    images_by_call: dict[str, list[str]] = {}
    for event in events:
        if event.get("type") != "model_visual_input":
            continue
        paths = [path for path in (event.get("image_paths") or []) if path]
        if not paths and event.get("image_path"):
            paths = [event["image_path"]]
        images_by_call.setdefault(str(event.get("call_id")), []).extend(paths)

    steps: list[dict[str, Any]] = []
    calls: dict[str, dict[str, Any]] = {}
    pending_reasoning: list[str] = []
    for event in events:
        kind = event.get("type")
        if kind == "reasoning":
            pending_reasoning.extend(str(item) for item in event.get("summary") or [])
        elif kind == "tool_call":
            call_id = str(event.get("call_id"))
            step = {
                "index": len(steps) + 1,
                "round": event.get("round"),
                "call_id": call_id,
                "name": event.get("name"),
                "arguments": event.get("arguments") or {},
                "decision_summary": event.get("decision_summary", ""),
                "reasoning": list(pending_reasoning),
                "time": event.get("time"),
            }
            pending_reasoning = []
            calls[call_id] = step
            steps.append(step)
        elif kind == "tool_result":
            step = calls.get(str(event.get("call_id")))
            if step is None:
                continue
            payload = event.get("result") or {}
            step["success"] = bool(event.get("success", payload.get("success")))
            step["message"] = payload.get("message")
            step["observation"] = payload.get("observation")
            step["duration_ms"] = payload.get("duration_ms")
            if step["time"] and event.get("time"):
                step["elapsed_s"] = round(float(event["time"]) - float(step["time"]), 2)

    for step in steps:
        paths = images_by_call.get(step["call_id"], [])
        step["image_count"] = len(paths)
        step["images"] = (
            export_frames(paths, session, frames_out, frame_width) if (frames_out and paths) else []
        )

    final_texts = [str(event.get("text", "")) for event in events if event.get("type") == "assistant_message"]
    user_messages = [str(event.get("text", "")) for event in events if event.get("type") == "user_message"]
    session_start = next((event for event in events if event.get("type") == "session_start"), {})
    usage = [event.get("usage") for event in events if event.get("type") == "model_response"]
    total_output = sum(
        int((item or {}).get("output_tokens") or 0) for item in usage if isinstance(item, dict)
    )
    return {
        "session": session.name,
        "task": manifest.get("task") or result.get("task"),
        "task_title": (session_start.get("task") or {}).get("title"),
        "task_prompt": (session_start.get("task") or {}).get("task_prompt"),
        "difficulty": manifest.get("benchmark_difficulty") or result.get("difficulty"),
        "model": manifest.get("model") or result.get("model"),
        "seed": manifest.get("seed"),
        "tools": agent_input.get("function_schemas") or [],
        "user_message": user_messages[0] if user_messages else "",
        "steps": steps,
        "final_message": final_texts[-1] if final_texts else "",
        "answer": episode.get("candidate_answer"),
        "hypotheses": episode.get("hypotheses") or [],
        "result": {
            key: result.get(key)
            for key in (
                "score",
                "passed",
                "score_components",
                "score_weights",
                "hard_gates",
                "failed_gates",
                "version",
                "details",
                "evidence",
                "truth",
                "ground_truth",
                "measurement_source",
                "tool_call_count",
            )
        },
        "model_output_tokens": total_output or None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", type=Path, required=True, action="append")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--frames-out", type=Path)
    parser.add_argument("--frame-width", type=int, default=1100)
    args = parser.parse_args()
    reports = [
        collect(path.expanduser().resolve(), frames_out=args.frames_out, frame_width=args.frame_width)
        for path in args.session
    ]
    args.out.write_text(json.dumps(reports, ensure_ascii=False, indent=2) + "\n")
    for report in reports:
        print(
            f"{report['session']}: {len(report['steps'])} tool calls, "
            f"{sum(step['image_count'] for step in report['steps'])} model images"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
