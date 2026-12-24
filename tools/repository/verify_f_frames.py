"""Check the December F smoke archives and exercise F02. No online dependencies."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from phybench_v2.core.visual_events import VisualEventStore

RELEASE = "6e87453c94244eefb4b1e20dd41b2c554490e91361b39253a9b1b0ea7e23e5ae"
ARCHIVE = ROOT / "runs" / "f_stage_codex_20261223"
VIEWS = {
    "circuit": "meters",
    "rc_circuit_fault": "resistance_meter",
    "hysteresis_memory_identification": "instruments",
    "electrochemical_impedance_identification": "impedance_meter",
    "ammeter_calibration_fault": "deflection_meter",
    "opamp_distortion_diagnosis": "scope",
    "battery_polarization_diagnosis": "meter",
    "hall_transport_identification": "instruments",
    "resistivity_interface_identification": "instruments",
}


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def verify():
    with (ROOT / "docs/v2_audit/task_scientific_audit.csv").open(encoding="utf-8-sig", newline="") as file:
        ids = [r[0] for r in csv.reader(file) if r[3].startswith("Lab 1 ")]
    require(sorted(ids) == sorted(VIEWS), "electrical scope drift")
    store = VisualEventStore()
    cases, workers, hashes = [], {}, set()
    for index, folder in (("f03", "current_release"), ("instrument", "current_release_instruments")):
        manifest = ARCHIVE / f"current-release-{index}-captures.json"
        doc = json.loads(manifest.read_text(encoding="utf-8-sig"))
        require(doc["release_id"] == RELEASE and doc["formal_evaluation"] is False, str(manifest))
        require(sorted(t["task"] for t in doc["tasks"]) == sorted(ids), "incomplete or duplicate coverage")
        for t in doc["tasks"]:
            task = t["task"]
            overview = index == "f03"
            view = "overview" if overview else VIEWS[task]
            require(t["view"] == view and t["capture_succeeded"] is True, task)
            require(workers.setdefault(task, t["worker"]) == t["worker"], task)
            if overview:
                require(t["release_id"] == RELEASE and t["source"] == "isaac_viewport_rgb", task)
            path = ARCHIVE / folder / (task + ".png")
            data = path.read_bytes()
            require(t["bytes"] == len(data) and t["sha256"] == hashlib.sha256(data).hexdigest(), path)
            with Image.open(io.BytesIO(data)) as image:
                require(image.format == "PNG" and image.size == (1280, 720) and image.mode == "RGBA", path)
                require(t["dimensions_px"] == list(image.size), path)
                image.verify()
            with Image.open(io.BytesIO(data)) as image:
                require(image.getextrema()[3] == (255, 255), path)
                stats = ImageStat.Stat(image)
                require(max(stats.stddev[:3]) > 1 and max(stats.mean[:3]) > 1, path)
                raw = image.tobytes()
                event = str(len(cases))
                frame = store.record_acquisition(event_id=event, timestamp_s=len(cases), width=1280,
                                                 height=720, pixel_bytes=raw, readings={})
                require(frame.pixel_sha256 not in hashes, "duplicate decoded frame")
                hashes.add(frame.pixel_sha256)
                panel = store.capture_panel(event)
                box = (377, 161, 873, 542)
                crop = store.crop_history(panel["frame_id"], box)
                reference = image.crop(box).tobytes()
                require(store.frame_pixels(crop.frame_id) == reference, path)
                require(crop.pixel_sha256 == hashlib.sha256(reference).hexdigest(), path)
                cases.append(dict(task=task, view=view, event=event, sha256=t["sha256"],
                                  source_tag=t.get("source"), rgba_sha256=frame.pixel_sha256))
    for case in cases:
        receipt = store.replay_view(case["event"])
        digest = hashlib.sha256(store.frame_pixels(receipt["frame_id"])).hexdigest()
        require("readings" not in receipt and digest == case["rgba_sha256"], case["task"])
    require((store.acquisition_count, store.clock_s) == (18, 17), "replay advanced clock")
    return {"release_id": RELEASE, "formal_evaluation": False, "scope": "archived default-state images",
            "synthetic_event_ids_and_times": True, "readability_verified": False, "G12_pass": False,
            "count": len(cases), "frames": cases}


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
