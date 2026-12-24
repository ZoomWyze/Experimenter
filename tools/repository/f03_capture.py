"""F03 private staging capture. Default offline plan runs no renderer or model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import uuid

RELEASE = "6e87453c94244eefb4b1e20dd41b2c554490e91361b39253a9b1b0ea7e23e5ae"
LEVELS = ("L1", "L2", "L3", "L4")
JOBS = {
    "circuit": (1, [("close_switch", {})]),
    "ammeter_calibration_fault": (1, [("set_source", {"voltage_v": 0.6})]),
    "battery_polarization_diagnosis": (1, [("measure_ocv", {})]),
    "hysteresis_memory_identification": (2, [
        ("connect_sample", {}), ("ramp_field", {"target_a_m": 1800, "duration_s": 1.0})]),
    "electrochemical_impedance_identification": (2, [("load_cell", {}), ("acquire", {"cycles": 3})]),
    "opamp_distortion_diagnosis": (2, [("acquire_scope", {})]),
    "hall_transport_identification": (2, [
        ("set_current", {"current_ma": 0.7}), ("set_field", {"field_t": 1.5}), ("acquire", {})]),
    "rc_circuit_fault": (3, [("select_resistor", {"selection": "device"}),
                            ("start_cycle", {"mode": "charge"}), ("wait", {"seconds": 2.0})]),
    "resistivity_interface_identification": (3, [("acquire", {})]),
}


TRACE_TASK = "hysteresis_memory_identification"


def panel_plan():
    """Exercise displays left empty by the one-sample plan, plus adjacent loads."""
    extra = {
        "circuit": [("set_rheostat", {"resistance_ohm": x}) for x in (10.2, 10.4)],
        "battery_polarization_diagnosis": [("pulse", {"current_a": 0.7, "duration_s": 60.0})],
        "opamp_distortion_diagnosis": [("measure_rails", {}), ("acquire_step", {})],
        "electrochemical_impedance_identification": [
            ("set_frequency", {"frequency_hz": 200.0}), ("acquire", {"cycles": 3})],
        "hall_transport_identification": [("set_field", {"field_t": -1.5}), ("acquire", {})],
        "resistivity_interface_identification": [
            ("select_array", {"center_m": 0.0, "spacing_m": 8.0}), ("acquire", {})],
    }
    return {task: (JOBS[task][0], JOBS[task][1] + actions) for task, actions in extra.items()}


def trace_plan():
    shard, actions = JOBS[TRACE_TASK]
    return {TRACE_TASK: (shard, actions[:2] + [("set_display_page", {"page": page}) for page in (1, 2, 0)])}


def check_page_change(before, after, page):
    """Page navigation cannot change measurements or replace their event."""
    require(after["display_page"] == page, "wrong display page")
    require(len(after["displayed"]) == 74, "expected 37 H/B pairs")
    expected = dict(before, display_page=page)
    require(snapshot(expected) == snapshot(after), "paging changed measurements or event identity")


def check_receipt(task, step):
    """Validate the visual lab receipt against its private, same-operation display."""
    receipt = step["visual_receipt"]
    require(receipt["success"] is True, "unsuccessful operation")
    obs = receipt["observation"]
    require(not any(k in obs for k in ("displayed", "instrument_records", "events", "anomaly")),
            "private state in receipt")
    if task == "circuit":
        require(not {"voltage_v", "current_a"} & obs.keys(), "meter reading in visual receipt")
        if step["name"] != "observe":
            row, display = step["meter_row"], step["display"]
            require(obs["reading_id"] == row["reading_id"] and obs["reading"] == row["index"] == display["reading"],
                    "wrong circuit event")
            require(all(row[k] == display[k] for k in ("voltage_v", "current_a", "rheostat_ohm")),
                    "wrong circuit display")
        return
    rows = obs.get("readings", [])
    if rows:
        display = step["display"]
        records = display.get("displayed", display.get("instrument_records"))
        by_id = {r["reading_id"]: r for r in records}
        require(len({r["reading_id"] for r in rows}) == len(rows), "duplicate visual reading")
        for r in rows:
            host = by_id[r["reading_id"]]
            require("value" not in r and r["instrument"] == host["instrument"] and r["unit"] == host["unit"],
                    "wrong visual reading or numeric shortcut")
            if "event_id" in r:
                require(r["event_id"] == host["event_id"] == obs["event_id"], "wrong measurement event")


def require(ok, description):
    if not ok:
        raise ValueError(description)


def worker(task, level):
    return ("gpt-" if level in ("L1", "L3") else "micius-") + str(JOBS[task][0])


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(obj):
    return digest(json.dumps(obj, sort_keys=True, allow_nan=False).encode())


def views_for(request):
    if not request:
        return []
    mode = request.get("capture_mode", "single")
    require(mode in ("single", "views"), "unsupported camera mode")
    views = request["views"] if mode == "views" else [request["view"]]
    require(views and len(set(views)) == len(views), "empty or duplicate camera list")
    return views


def validate_response(obs, request):
    views = views_for(request)
    mode = request.get("capture_mode", "single")
    expected = "isaac_viewport_rgb_views" if mode == "views" else "isaac_viewport_rgb"
    require(obs["source"] == expected and obs["capture_mode"] == mode, "wrong Isaac source/mode")
    require(obs["visual_reading_only"] is True and obs["view"] == request["view"], "wrong view")
    frames = obs["frames"]
    require(len(frames) == obs["frame_count"] == len(views), "missing or extra frame")
    for i, (frame, view) in enumerate(zip(frames, views)):
        actual = frame.get("view", obs["view"] if mode == "single" else None)
        require(actual == view and frame["frame_index"] == i, "camera or frame order mismatch")
        require(frame["mime_type"] == "image/png", "expected PNG")
    return frames


def frame_record(base, filename, view):
    path = Path(filename).resolve(strict=True)
    require(path.parent == (base / "frames").resolve() and path.is_relative_to(base.resolve()), "foreign path")
    data = path.read_bytes()
    require(data[:16] == b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR", "invalid PNG")
    require(struct.unpack(">II", data[16:24]) == (1280, 720), "unexpected frame dimensions")
    return dict(file="frames/" + path.name, view=view, sha256=digest(data), bytes=len(data))


class Journal:
    def append(self, event):
        pass


def exercise(task, level, base, sv=None, *, jobs=None):
    from phybench.studio.catalog import TASKS
    from phybench.robot_free.plugins import get_robot_free_plugin
    from phybench.robot_free.isolation import sanitize_public

    allowed = {x["name"]: x["parameters"] for x in TASKS[task].tools}
    views = allowed["observe"]["properties"]["view"]["enum"]
    require(views and len(set(views)) == len(views), "invalid registered views")
    lab = get_robot_free_plugin(task).create_visual_lab(seed=7, difficulty=level, output_dir=base)
    sid = "f03-" + uuid.uuid4().hex
    out = dict(task=task, level=level, worker=worker(task, level), seed=7, views=views, steps=[],
               formal_evaluation=False, release_id=RELEASE if sv else None, session=sid, ok=False)
    if sv:
        health = sv._get_json(sv.ISAAC_HEALTH_URL)
        require(health["ready"] and not health.get("scene_owner"), "renderer busy or unavailable")
        inst = sv.Session(sid, task, 7, level, base, lab, None, Journal())
    try:
        if sv:
            inst.switch_scene(claim=True)
            require(sv._get_json(sv.ISAAC_HEALTH_URL)["scene_owner"] == sid, "lease mismatch")
        actions = (JOBS if jobs is None else jobs)[task][1] + [("observe", dict(view=v, tag=v)) for v in views]
        for name, params in actions:
            require(name in allowed, "unregistered action")
            original = json.loads(json.dumps(lab.scene_state(), allow_nan=False))
            before = snapshot(original)
            result = sanitize_public(getattr(lab, name)(**params))
            require(result.get("success") is True, f"{task}/{level}/{name} failed")
            request = lab.capture_request(name, params, result)
            expected = views_for(request)
            state = json.loads(json.dumps(lab.scene_state(), allow_nan=False))
            after = snapshot(state)
            if name == "set_display_page":
                check_page_change(original, state, params["page"])
            if name == "observe":
                require(before == after and expected, f"{task}/{params['view']} changed state or omitted capture")
            step = dict(name=name, params=params, cameras=expected, before=before, after=after, frames=[])
            if expected:
                step["expected_source"] = ("isaac_viewport_rgb_views" if request.get("capture_mode") == "views"
                                           else "isaac_viewport_rgb")
            if sv:
                step["visual_receipt"] = json.loads(json.dumps(result, allow_nan=False))
                if task == "circuit" and name != "observe":
                    step["meter_row"] = json.loads(json.dumps(lab._readings[-1], allow_nan=False))
                response = inst.send_scene(name, params, result)
                require(snapshot(lab.scene_state()) == after, "capture changed the display")
                if expected:
                    obs = response["observation"]
                    frames = validate_response(obs, request)
                    step["source"] = obs["source"]
                    step["frames"] = [frame_record(base, f["image_path"], v) for f, v in zip(frames, expected)]
                    # Private sidecar binds all delivered cameras to this pre-render display.
                    step["display"] = state
            out["steps"].append(step)
        displayed = [lab.scene_state()] if task == "circuit" else lab._displayed
        require(displayed and any(s["cameras"] for s in out["steps"] if s["name"] != "observe"),
                "no captured measurement")
        out["reading_count"] = len(displayed)
        out["ok"] = True
    finally:
        if sv:
            if sv._get_json(sv.ISAAC_HEALTH_URL)["scene_owner"] == sid:
                response = sv._post_json(sv.ISAAC_CONTROL_URL, dict(type="release_scene", task=task, session_id=sid))
                require(response["accepted"], "release refused")
            out["released"] = not sv._get_json(sv.ISAAC_HEALTH_URL)["scene_owner"]
            require(out["released"], "scene release unconfirmed")
            (base / "capture.json").write_text(json.dumps(out, allow_nan=False, indent=2), encoding="utf-8")
    return out


def capture(run, name):
    from phybench.studio import server as sv
    require(re.fullmatch(r"f03-[a-zA-Z0-9_-]{1,64}", run), "use a fresh f03- run name")
    require(re.fullmatch(r"(gpt|micius)-[123]", name), "invalid worker")
    port = 49320 + int(name[-1]) + (3 if name.startswith("micius") else 0)
    endpoint = f"http://127.0.0.1:{port}"
    require(sv.ISAAC_CONTROL_URL == endpoint + "/command" and sv.ISAAC_HEALTH_URL == endpoint + "/health",
            "unexpected worker route")
    manifest = json.loads(Path("/release/manifest.json").read_text())
    require(manifest["release_id"] == RELEASE, "release mismatch")
    require(not any(re.search(r"^PHYBENCH_.*(ORACLE|DEBUG|TRUTH)", k, re.I) for k in os.environ),
            "unexpected privileged configuration")
    cases = [(t, l) for t in JOBS for l in LEVELS if worker(t, l) == name]
    require(cases, "empty shard")
    root = sv.RUN_ROOT / run
    root.mkdir(exist_ok=False, mode=0o700)
    for task, level in cases:
        base = root / task / level
        base.mkdir(parents=True, exist_ok=False)
        exercise(task, level, base, sv)
        print(name, task, level, "captured", flush=True)


def offline(jobs=None):
    jobs = JOBS if jobs is None else jobs
    root = Path(__file__).resolve().parents[2]
    formal = json.loads((root / "tools/evaluation/formal_50_tasks.json").read_text())["tasks"]
    require(len(formal) == len(set(formal)) == 50, "formal selection mismatch")
    for t in jobs:
        require(formal.index(t) // 17 + 1 == jobs[t][0], "task shard drift")
    with tempfile.TemporaryDirectory() as tmp:
        for task in jobs:
            for level in LEVELS:
                base = Path(tmp) / task / level
                base.mkdir(parents=True)
                yield exercise(task, level, base, jobs=jobs)



def verify_case(case, plan, base):
    """Check private capture evidence against an independently regenerated camera plan."""
    for k in ("task", "level", "seed", "worker", "views", "reading_count"):
        require(case[k] == plan[k], f"{k} mismatch in {base}")
    require(case["release_id"] == RELEASE and case["formal_evaluation"] is False, "wrong release or scope")
    require(case["ok"] is True and case["released"] is True, "failed capture or unreleased lease")
    require(len(case["steps"]) == len(plan["steps"]), "incomplete operation list")
    previous = None
    seen = set()
    camera_by_hash = {}
    last_display = None
    for step, ref in zip(case["steps"], plan["steps"]):
        for k in ("name", "params", "cameras"):
            require(step[k] == ref[k], f"{k} drift in {base}")
        require(previous is None or step["before"] == previous, "display chain broken")
        previous = step["after"]
        if step["name"] == "observe":
            require(step["before"] == step["after"], "observation changed display")
        cameras = ref["cameras"]
        require(len(step["frames"]) == len(cameras), "frame count mismatch")
        if "visual_receipt" in step:
            check_receipt(case["task"], step)
        if not cameras:
            continue
        require(step["source"] == ref["expected_source"], "wrong frame source")
        require(snapshot(step["display"]) == step["after"], "display snapshot mismatch")
        if step["name"] == "set_display_page":
            require(last_display is not None and cameras == ["flux_meter"], "missing prior sweep or wrong meter")
            check_page_change(last_display, step["display"], step["params"]["page"])
        last_display = step["display"]
        for frame, view in zip(step["frames"], cameras):
            file = frame["file"]
            require(re.fullmatch(r"frames/[\w.-]+\.png", file) and file not in seen, "foreign or reused frame")
            seen.add(file)
            require(camera_by_hash.setdefault(frame["sha256"], view) == view, "identical image across cameras")
            require(frame_record(base, base / file, view) == frame, "frame receipt mismatch")
            from PIL import Image, ImageStat
            with Image.open(base / file) as image:
                require(image.format == "PNG" and image.mode in ("RGB", "RGBA"), "unexpected format")
                image.verify()
            with Image.open(base / file) as image:
                if image.mode == "RGBA":
                    require(image.getextrema()[3] == (255, 255), "nonopaque frame")
                stats = ImageStat.Stat(image)
                require(max(stats.stddev[:3]) > 1 and max(stats.mean[:3]) > 1, "blank or black frame")
    require(seen == {"frames/" + f.name for f in (base / "frames").glob("*.png")}, "extra image")
    return len(seen)


def verify_batch(root, *, jobs=None, require_receipts=False):
    jobs = JOBS if jobs is None else jobs
    paths = sorted(root.rglob("capture.json"))
    require(len(paths) == len(jobs) * len(LEVELS), "incomplete capture batch")
    pending = {(c["task"], c["level"]): c for c in offline(jobs)}
    sessions = set()
    count = 0
    for path in paths:
        case = json.loads(path.read_text(encoding="utf-8"))
        if require_receipts:
            require(all("visual_receipt" in s for s in case["steps"]), "missing panel receipt")
        key = case["task"], case["level"]
        require(key in pending, "duplicate or unknown task and level")
        require(path.parent.resolve().is_relative_to(root.resolve()), "foreign evidence path")
        sid = case["session"]
        require(re.fullmatch(r"f03-[a-f0-9]{32}", sid) and sid not in sessions, "invalid or reused session")
        sessions.add(sid)
        count += verify_case(case, pending.pop(key), path.parent)
    require(not pending, "missing case")
    return dict(episodes=len(paths), frames=count, formal_evaluation=False,
                readability_verified=False, G12_pass=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--capture", nargs=2, metavar=("RUN", "WORKER"))
    supplements = parser.add_mutually_exclusive_group()
    supplements.add_argument("--trace-pages", action="store_true", help="Separate four-case hysteresis paging supplement")
    supplements.add_argument("--active-panels", action="store_true", help="Additional loads, rails, step and multi-point plots")
    args = parser.parse_args()
    if args.trace_pages:
        JOBS = trace_plan()
    elif args.active_panels:
        JOBS = panel_plan()
    if args.verify:
        print(json.dumps(verify_batch(args.verify, require_receipts=args.active_panels)))
    elif args.capture:
        capture(*args.capture)
    else:
        cases = list(offline())
        print(json.dumps(dict(mode="visual_contract_preflight", formal_evaluation=False, rendered=False,
                              episodes=len(cases), registered_view_requests=sum(len(c["views"]) for c in cases),
                              expected_frames=sum(len(s["cameras"]) for c in cases for s in c["steps"]))))
