"""Private J01 engineering bridge. Render immutable native events, never re-simulate via Studio."""
import json
import math
from pathlib import Path
import uuid

from tools.repository import f03_capture as f03


def scan_projection(history):
    """One archived detector table for 81 distinct native acquisitions.

    The old camera requires short panel IDs. Retain their native sources in the
    private journal, including the position control for each detector sample.
    """
    import hashlib
    f03.require(len(history) == 81, "incomplete sweep")
    key = "S" + hashlib.sha256(history[0]["display"]["event_id"].encode()).hexdigest()[:10]
    rows, aliases = [], {}
    def add(suffix, instrument, value, **kwargs):
        rows.append(dict(event_id=key, reading_id=key + ":" + suffix, instrument=instrument,
                         value=value, **kwargs))
    add("w", "wavelength_nm", 500)
    add("D", "screen_distance_m", 1.)
    for i, item in enumerate(history):
        r, event = item["result"], item["display"]
        f03.require(event["acquisition_index"] == i and event["event_id"] == r["event_id"]
                    and event["episode_id"] == history[0]["display"]["episode_id"]
                    and event["channels"][0]["reading_id"] == r["reading_id"]
                    and round(event["channels"][0]["value"], 3) == r["intensity"]
                    and r["distance_m"] == 1 and r["wavelength_nm"] == 500
                    and r["y_mm"] == (i - 40) / 5, "detector drift")
        add(f"y{i:02d}", "screen_position_mm", r["y_mm"], sample_index=i)
        add(f"I{i:02d}", "intensity", r["intensity"], sample_index=i, position_mm=r["y_mm"])
        aliases[rows[-1]["reading_id"]] = r["reading_id"]
    f03.require(len(set(aliases.values())) == 81, "reused sample")
    return dict(wavelength_nm=500, distance_m=1., displayed=rows, patterns=[
        dict(event_id=key, wavelength_nm=500, distance_m=1., reading_ids=[r["reading_id"] for r in rows])]), aliases


def project(task, item, args, page=0):
    # Only public readings and controls enter the scene adapter.
    r, event = item["result"], item["display"]
    f03.require(event["event_id"] == r.get("event_id") and event["acquisition_index"] == 0, "wrong event")
    if task in ("photoelectric_effect_identification", "calorimeter_fault_diagnosis"):
        channel, = event["channels"]
        key, unit, places = (("photocurrent", "rel", 3) if task.startswith("photoelectric_")
                            else ("temperature_c", "degC", 2))
        f03.require(channel["quantity"] == key and channel["unit"] == unit and
                    channel["reading_id"] == r["reading_id"] and
                    round(channel["value"], places) == r[key], "native reading mismatch")
        if key == "temperature_c":
            return dict(unit=unit, temperature_c=r[key], power_w=args["power_w"], seconds=args["seconds"])
        f03.require(all(args[k] == r[k] for k in ("frequency_hz", "voltage_v", "intensity")), "controls")
        return dict(unit=unit, displayed=[
            dict(instrument="frequency_Hz", value=r["frequency_hz"] / 1e14),
            dict(instrument="bias_V", value=r["voltage_v"]),
            dict(instrument="intensity", value=r["intensity"]),
            dict(instrument="photocurrent", value=r[key])])
    if task == "bell_correlation_identification":
        rows = [dict(reading_id=i, instrument=k, value=r["counts"][k], unit="count")
                for i, k in enumerate(("pp", "pm", "mp", "mm"), 1)]
        return dict(**args, readings=rows, displayed=rows,
                    events=[dict(conditions=args, reading_ids=[1, 2, 3, 4], event_id=event["event_id"])])
    if task == "calorimetry":
        return dict(mixed=True, thermometer_in="calorimeter", temperature_c=r["temperature_c"],
                    time_s=r["seconds_after_mixing"], reading=0)
    if task == "michelson_refractivity_identification":
        return dict(pressure_kpa=r["pressure_kpa"], hold_s=r.get("hold_s", 0), readings=[r])
    if task == "powder_lattice_identification":
        peaks = r["peaks_deg"]
        count = max(1, math.ceil(len(peaks) / 24))
        f03.require(0 <= page < count, "invalid scan page")
        rows = [dict(reading_id=i, value=v) for i, v in enumerate(peaks)][page*24:(page+1)*24]
        return dict(displayed=rows, stop=args["stop_deg"], wavelength=.15406, sample="unknown",
                    events=[dict(ids=[r["reading_id"] for r in rows], index=1, sample="unknown", wavelength=.15406,
                                 start=args["start_deg"], stop=args["stop_deg"],
                                 mode=f"page {page+1}/{count}" if count > 1 else "scan")])
    if task == "refraction":
        a = math.radians(r["incident_angle_deg"])
        b = math.radians(r["refracted_angle_deg"])
        f03.require(args.get("incident_side", "air_to_medium") == "air_to_medium", "wrong incidence")
        return dict(laser_emitted=True, solution=dict(wavelength_nm=r["wavelength_nm"],
                    incident_side="air_to_medium", incident_segment=[[-math.sin(a), -math.cos(a)], [0, 0]],
                    reflected_segment=[[0, 0], [math.sin(a), -math.cos(a)]],
                    transmitted_segment=[[0, 0], [math.sin(b), math.cos(b)]]))
    if task == "spectral_mixture_prep":
        return dict(instrument_records=[dict(instrument="absorbance", value=r["absorbance"],
                                             wavelength_nm=r["wavelength_nm"])])
    if task == "thermal_conductivity_identification":
        rows = [dict(instrument="temperature_C", value=t, position_mm=i * 50.)
                for i, t in enumerate(r["temperatures_c"])]
        f03.require(len(rows) == 5, "sensor count")
        return dict(power_W=r["power_w"], steady_state=True,
                    displayed=[dict(instrument="power_W", value=r["power_w"]), *rows])
    raise ValueError("no verified projection for this task")


class Panel:
    def __init__(self, state, views):
        self.state, self.views = state, views

    def scene_state(self):
        return self.state

    def capture_request(self, name, arguments, result):
        return dict(view=self.views[0], views=self.views, capture_mode="views")


def render(batch, worker, records, source, overlay=None):
    from phybench.studio import server as sv
    from phybench.studio.catalog import TASKS
    import re
    check = f03.require
    check(re.fullmatch("j01-[a-f0-9]{12}", batch) and worker in (1, 2, 3), "bad shard")
    url = "http://127.0.0.1:49120" if overlay else f"http://127.0.0.1:{49323 + worker}"
    check(sv.ISAAC_HEALTH_URL == url + "/health" and sv.ISAAC_CONTROL_URL == url + "/command", "route")
    check(json.loads(Path("/release/manifest.json").read_bytes())["release_id"] == f03.RELEASE, "release")
    base = sv.RUN_ROOT / batch
    base.mkdir(mode=0o700, exist_ok=False)
    pages = []
    for row in records:
        entry = next(a for a in row["history"] if "display" in a)
        count = max(1, math.ceil(len(entry["result"].get("peaks_deg", [])) / 24))
        pages.extend((row, page, count) for page in range(count))
    for row, page, count in pages:
        task = row["task"]
        standalone = task in ("photoelectric_effect_identification", "calorimeter_fault_diagnosis")
        check(standalone == bool(overlay), "isolated scene required")
        if standalone:
            module = Path("/workspace/phybench/src/phybench/tasks") / task / "isaac_scene.py"
            check(f03.digest(module.read_bytes()) == overlay, "scene source mismatch")
        level = row["level"]
        check(row["native_v2"] and row["seed"] == 0 and level in f03.LEVELS, "scope")
        entry = next(a for a in row["history"] if "display" in a)
        scan = task == "double_slit_geometry_identification"
        if scan:
            state, aliases = scan_projection(row["history"])
        else:
            state = project(task, entry, row["args"], page)
        observe, = [t for t in TASKS[task].tools if t["name"] == "observe"]
        views = observe["parameters"]["properties"]["view"]["enum"]
        check(len(views) == len(set(views)) and len(views) > 1, "view set")
        lab = Panel(state, views)
        directory = base / task / level
        if count > 1:
            directory = directory / f"page-{page+1}"
        directory.mkdir(parents=True, exist_ok=False)
        sid = "j01-" + uuid.uuid4().hex
        health = sv._get_json(sv.ISAAC_HEALTH_URL)
        check(health["ready"] and not health.get("scene_owner"), "renderer busy")
        inst = sv.Session(sid, task, 0, level, directory, lab, None, f03.Journal())
        report = dict(task=task, level=level, worker=worker, session=sid, seed=0, release=f03.RELEASE,
                      page=page, pages=count,
                      native_release=source, event=entry["display"], receipt=entry["result"],
                      views=views, state=state, digest=f03.snapshot(state), frames=[], ok=False,
                      released=False, model_requests=0, formal_evaluation=False)
        if overlay:
            report.update(overlay=overlay, isolated=True)
        if scan:
            report.pop("event")
            report.pop("receipt")
            report.update(history=row["history"], intensity_aliases=aliases)
        try:
            inst.switch_scene(claim=True)
            check(sv._get_json(sv.ISAAC_HEALTH_URL)["scene_owner"] == sid, "lease")
            # Isaac accepts at most eight cameras per request. Keep the lease
            # across groups so the nine-view detector never reacquires.
            for start in range(0, len(views), 6):
                lab.views = views[start:start+6]
                check(sv._get_json(sv.ISAAC_HEALTH_URL)["scene_owner"] == sid, "lease")
                resp = inst.send_scene("observe", dict(view=lab.views[0]), {"success": True, "observation": {}})
                frames = f03.validate_response(resp["observation"], lab.capture_request(None, None, None))
                report["frames"].extend(f03.frame_record(directory, f["image_path"], v)
                                        for f, v in zip(frames, lab.views))
                check(f03.snapshot(lab.scene_state()) == report["digest"], "display changed")
            report["ok"] = True
        finally:
            try:
                if sv._get_json(sv.ISAAC_HEALTH_URL).get("scene_owner") == sid:
                    check(sv._post_json(sv.ISAAC_CONTROL_URL, dict(type="release_scene",
                          task=task, session_id=sid))["accepted"], "release denied")
                report["released"] = sv._get_json(sv.ISAAC_HEALTH_URL).get("scene_owner") != sid
            finally:
                (directory / "capture.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(task, level, len(views), report["released"], flush=True)
