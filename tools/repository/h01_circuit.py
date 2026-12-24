"""Private H01 development checks. Never opens an API or starts a model run."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform

from phybench.core.admission import formal_task_ids, validate_run_scope
from phybench_v2.labs import open_task_lab
from tools.repository import f03_capture as f03

ROOT = Path(__file__).resolve().parents[2]
VIEWS = ("overview", "voltmeter", "ammeter", "rheostat", "meters")
METERS = ("voltmeter", "ammeter")
SEED = 7
LOADS = (10., 10.2, 10.4, 4., 16., 10.)


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sources():
    paths = [Path(__file__).resolve(), Path(f03.__file__).resolve(),
             ROOT / "tools/evaluation/formal_50_tasks.json",
             ROOT / "src/phybench/tasks/circuit/spec.py"]
    paths.extend(sorted((ROOT / "src/phybench_v2").rglob("*.py")))
    return {p.relative_to(ROOT).as_posix(): fingerprint(p) for p in paths}


def reduced_plan():
    f03.require("circuit" in formal_task_ids(), "circuit outside selection")
    validate_run_scope(SEED, development=True, task_ids=["circuit"])
    return dict(scope="H01-reduced", formal_evaluation=False, planned=[
        dict(model="micius-plus", task="circuit", level="L1", seed=SEED,
             track=t, max_output_tokens=8192, max_attempts=1,
             max_requests_including_reader_and_retries=200, max_interactions=200,
             required_result="observation_review") for t in ("numeric-model", "visual")],
        original_planned=4, h02_authorized=False, model_requests=0, results=[],
        quoted_cost=None, provider_revision=None, dispatch_allowed=False)


def scene(reading, index):
    return dict(switch_closed=reading["closed"], rheostat_ohm=reading["rheostat_ohm"],
                rheostat_fraction=(reading["rheostat_ohm"] - 2) / 18,
                voltage_v=reading["voltage_v"], current_a=reading["current_a"], reading=index)


def controls():
    """Capture the V2 numeric projection once. Renderer receives the same display event."""
    sequence = []
    with open_task_lab("circuit", seed=SEED, difficulty="L1") as lab:
        f03.require(lab.native_v2, "wrong engine")
        for load in LOADS:
            before = lab.kernel.acquisition_index
            move = lab.dispatch("set_rheostat", args=[load])
            f03.require(move["success"] and lab.kernel.acquisition_index == before, "unexpected sample")
            for name in ("close_switch", "open_switch"):
                raw = lab.dispatch(name)
                f03.require(raw["success"], "sampling failed")
                reading = raw["result"]
                event = lab.tracker.replay_event(reading["event_id"])
                f03.require(event.acquisition_index == len(sequence), "nonconsecutive acquisition")
                for ch in event.channels:
                    f03.require(round(ch.value, 3) == reading[ch.quantity], "channel drift")
                sequence.append(dict(name=name, receipt=raw, display_event=asdict(event),
                                     scene=scene(reading, len(sequence))))
        f03.require(lab.kernel.verify_event_chain(), "invalid kernel history")
        return dict(seed=SEED, level="L1", task="circuit", controls=sequence,
                    kernel_events=[asdict(x) for x in lab.kernel.events])


def compare_archive(panels):
    candidates = [(p, json.loads(p.read_bytes())) for p in panels.rglob("capture.json")]
    (path, case), = [(p, c) for p, c in candidates if c["task"] == "circuit" and c["level"] == "L1"]
    f03.require(case["seed"] == SEED and case["release_id"] == f03.RELEASE
                and case["ok"] and case["released"] and not case["formal_evaluation"], "bad F evidence")
    rows = []
    with open_task_lab("circuit", seed=SEED, difficulty="L1") as lab:
        for step in case["steps"]:
            if step["name"] == "observe":
                continue
            f03.check_receipt("circuit", step)
            f03.require(f03.snapshot(step["display"]) == step["after"], "display digest mismatch")
            for frame in step["frames"]:
                f03.require(f03.frame_record(path.parent, path.parent / frame["file"], frame["view"])
                            == frame, "archived image drift")
            raw = lab.dispatch(step["name"], kwargs=step["params"])
            f03.require(raw["success"], "native replay failed")
            keys = ("voltage_v", "current_a")
            old = [step["meter_row"][k] for k in keys]
            native = [raw["result"].get(k) for k in keys]
            rows.append(dict(action=step["name"], params=step["params"], shanghai=old,
                             native=native, matching_display=old == native))
    f03.require(len(rows) == 3, "missing circuit checks")
    return dict(archive_sha256=fingerprint(path), renderer_release=f03.RELEASE,
                fields=["voltage_v", "current_a"], operations=rows)


def render_input(control):
    return dict(task="circuit", level="L1", seed=SEED, release=f03.RELEASE,
                views=list(VIEWS), checks=[dict(event=x["display_event"]["event_id"],
                name=x["name"], display=x["scene"]) for x in control["controls"]])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("panels", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    f03.require("microsoft" in platform.release().lower() and "wsl2" in platform.release().lower(),
                "use WSL2")
    data = controls()
    files = {"plan": reduced_plan(), "sources": sources(), "native": data,
             "legacy": compare_archive(args.panels), "render-input": render_input(data)}
    args.out.mkdir(exist_ok=False)
    for key, value in files.items():
        (args.out / (key + ".json")).write_text(
            json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("Offline control events:", len(data["controls"]), "Model requests: 0")


if __name__ == "__main__":
    main()
