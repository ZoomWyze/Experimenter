"""Durable, portable audit trail for Agent Studio sessions."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import threading
import time
from pathlib import Path
from typing import Any
from phybench.core.execution import atomic_json


SCHEMA_VERSION = "phybench.studio.trajectory.v1"
IMAGE_PATH_KEYS = {"image_path", "image_paths", "hand_image_path", "overview_image_path"}


def _json_default(value: Any) -> Any:
    if hasattr(value, "item"):
        return value.item()
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def _json_text(value: Any, *, indent: int | None = None) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        indent=indent,
        default=_json_default,
    )


def _atomic_json(path: Path, value: Any) -> None:
    atomic_json(path,value,default=_json_default)


def _candidate_image_paths(value: Any) -> list[str]:
    paths: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in IMAGE_PATH_KEYS and isinstance(item, str):
                paths.append(item)
            elif key in IMAGE_PATH_KEYS and isinstance(item, (list, tuple)):
                paths.extend(str(path) for path in item if isinstance(path, str))
            else:
                paths.extend(_candidate_image_paths(item))
    elif isinstance(value, (list, tuple)):
        for item in value:
            paths.extend(_candidate_image_paths(item))
    return paths


def describe_artifact(path_value: str, output_dir: Path) -> dict[str, Any] | None:
    """Return a portable, integrity-checked descriptor for one run artifact."""

    path = Path(path_value)
    # Model-visible results carry paths relative to the run folder.
    path = (path if path.is_absolute() else output_dir / path).resolve()
    root = output_dir.resolve()
    try:
        relative = path.relative_to(root)
    except ValueError:
        return None
    if not path.is_file():
        return None
    return {
        "path": relative.as_posix(),
        "mime_type": mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        "bytes": path.stat().st_size,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def read_trajectory(run_dir: str | Path) -> list[dict[str, Any]]:
    """Load and validate a trajectory in exact recorded order."""

    path = Path(run_dir) / "trajectory.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    sequences = [int(row["seq"]) for row in rows]
    if sequences != list(range(1, len(rows) + 1)):
        raise ValueError("trajectory sequence is incomplete or out of order")
    if any(row.get("schema_version") != SCHEMA_VERSION for row in rows):
        raise ValueError("trajectory schema version mismatch")
    return rows


def build_replay(run_dir: str | Path) -> Path:
    """Build an offline step-through replay without embedding image payloads."""

    run_dir = Path(run_dir)
    rows = read_trajectory(run_dir)
    payload = _json_text(rows).replace("<", "\\u003c")
    page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>AI4S-Experimenter trajectory replay</title>
<style>
:root{{--bg:#07101a;--panel:#0d1927;--line:#24364a;--text:#dce8f7;--muted:#8fa2b8;--cyan:#55e6d5;--violet:#b38cff}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:14px system-ui,sans-serif}}
header{{position:sticky;top:0;z-index:2;display:flex;gap:12px;align-items:center;padding:12px 18px;background:#09121de8;border-bottom:1px solid var(--line)}}
button,input{{accent-color:var(--cyan)}}button{{background:#122236;color:var(--text);border:1px solid #38516d;border-radius:8px;padding:7px 12px}}main{{max-width:1120px;margin:auto;padding:20px}}
.event{{background:var(--panel);border:1px solid var(--line);border-left:4px solid #526b85;border-radius:10px;padding:12px 14px;margin:10px 0}}.event.reasoning{{border-left-color:var(--violet)}}.event.tool_call,.event.tool_result{{border-left-color:#9b78d0}}.event.model_visual_input{{border-left-color:var(--cyan)}}
.meta{{color:var(--muted);font-size:12px;margin-bottom:7px}}pre{{white-space:pre-wrap;word-break:break-word;margin:7px 0 0;color:#cbd9eb}}img{{display:block;max-width:100%;max-height:720px;margin-top:10px;border-radius:8px;border:1px solid var(--line)}}
#position{{min-width:110px;color:var(--muted)}}#scrubber{{flex:1;max-width:500px}}
</style></head><body>
<header><strong>AI4S-Experimenter · Agent Studio Replay</strong><button id="prev">上一步</button><button id="play">播放</button><button id="next">下一步</button><input id="scrubber" type="range" min="0" max="{len(rows)}" value="{len(rows)}"><span id="position"></span></header>
<main id="timeline"></main><script id="trajectory" type="application/json">{payload}</script>
<script>
const rows=JSON.parse(document.getElementById('trajectory').textContent), timeline=document.getElementById('timeline');
const scrubber=document.getElementById('scrubber'), position=document.getElementById('position'), playButton=document.getElementById('play');let timer=null;
function block(tag,cls,text){{const node=document.createElement(tag);if(cls)node.className=cls;if(text!==undefined)node.textContent=text;return node}}
function render(limit){{timeline.replaceChildren();for(const event of rows.slice(0,limit)){{
 const card=block('section','event '+event.type);card.append(block('div','meta',`#${{event.seq}} · ${{event.type}} · ${{new Date(event.time*1000).toLocaleTimeString()}}`));
 const body={{...event}};delete body.seq;delete body.time;delete body.schema_version;delete body.type;delete body.artifacts;
 card.append(block('pre','',JSON.stringify(body,null,2)));
 if(event.type==='model_visual_input')for(const artifact of event.artifacts||[]){{const image=document.createElement('img');image.src=artifact.path.split('/').map(encodeURIComponent).join('/');image.alt=artifact.path;card.append(image)}}
 timeline.append(card)}}position.textContent=`${{limit}} / ${{rows.length}}`;window.scrollTo(0,document.body.scrollHeight)}}
function setPosition(value){{const n=Math.max(0,Math.min(rows.length,Number(value)));scrubber.value=n;render(n)}}
scrubber.oninput=()=>setPosition(scrubber.value);document.getElementById('prev').onclick=()=>setPosition(Number(scrubber.value)-1);document.getElementById('next').onclick=()=>setPosition(Number(scrubber.value)+1);
playButton.onclick=()=>{{if(timer){{clearInterval(timer);timer=null;playButton.textContent='播放';return}}if(Number(scrubber.value)>=rows.length)setPosition(0);playButton.textContent='暂停';timer=setInterval(()=>{{if(Number(scrubber.value)>=rows.length){{clearInterval(timer);timer=null;playButton.textContent='播放'}}else setPosition(Number(scrubber.value)+1)}},500)}};
render(rows.length);
</script></body></html>"""
    output = run_dir / "replay.html"
    output.write_text(page, encoding="utf-8")
    return output


class TrajectoryJournal:
    """Append-only public event journal plus a small mutable manifest."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        session_id: str,
        task_id: str,
        seed: int,
        model: str,
        benchmark_difficulty: str | None = None,
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.output_dir / "trajectory.jsonl"
        if self.path.exists():
            raise FileExistsError(f"trajectory already exists: {self.path}")
        self.session_id = str(session_id)
        self.task_id = str(task_id)
        self.seed = int(seed)
        self.model = str(model)
        self.benchmark_difficulty = (
            str(benchmark_difficulty) if benchmark_difficulty is not None else None
        )
        self.created_at = time.time()
        self.event_count = 0
        self.status = "created"
        self.provenance = None
        self._lock = threading.RLock()
        self._write_manifest()

    def _write_manifest(self) -> None:
        _atomic_json(
            self.output_dir / "trajectory_manifest.json",
            {
                "schema_version": SCHEMA_VERSION,
                "session_id": self.session_id,
                "task": self.task_id,
                "seed": self.seed,
                "model": self.model,
                "benchmark_difficulty": self.benchmark_difficulty,
                "created_at": self.created_at,
                "updated_at": time.time(),
                "event_count": self.event_count,
                "status": self.status,
                "provenance": self.provenance,
                "trajectory": "trajectory.jsonl",
                "replay": "replay.html" if (self.output_dir / "replay.html").is_file() else None,
                "artifacts": "frames/",
            },
        )

    def append(self, event: dict[str, Any]) -> dict[str, Any]:
        """Persist one UI event, adding portable artifact checksums when present."""

        with self._lock:
            row = json.loads(_json_text({"schema_version": SCHEMA_VERSION, **event}))
            artifacts = []
            seen = set()
            for path_value in _candidate_image_paths(row):
                descriptor = describe_artifact(path_value, self.output_dir)
                if descriptor and descriptor["path"] not in seen:
                    seen.add(descriptor["path"])
                    artifacts.append(descriptor)
            if artifacts:
                row["artifacts"] = artifacts
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(_json_text(row) + "\n")
                stream.flush()
            self.event_count += 1
            if row.get("type") == "status":
                self.status = str(row.get("state") or self.status)
            elif row.get("type") == "error":
                self.status = "error"
            if row.get("type") == "session_start" and isinstance(row.get("agent_input"), dict):
                self.provenance = row.get("provenance")
                _atomic_json(self.output_dir / "agent_input.json", row["agent_input"])
            self._write_manifest()
            if row.get("type") == "status" and (row.get("state") == "complete" or row.get("terminal")):
                build_replay(self.output_dir)
                self._write_manifest()
            return row
