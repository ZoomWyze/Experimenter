"""Private renderer-only control, run in the approved Shanghai Studio worker.

Use the F03 capture helpers and a WSL2-generated render-input.json. No model.
"""
import json
from pathlib import Path
import re
import uuid

from tools.repository import f03_capture as f03


class FrozenPanel:
    def scene_state(self):
        return self.current["display"]

    def capture_request(self, name, arguments, result):
        view = arguments.get("view", "meters")
        if view == "meters":
            return dict(view=view, capture_mode="views", views=["voltmeter", "ammeter"])
        return dict(view=view, capture_mode="single")


def capture_panel_batch(data, batch):
    from phybench.studio import server as sv
    from phybench.studio.catalog import TASKS
    url = "http://127.0.0.1:49324"
    check = f03.require
    check(sv.ISAAC_CONTROL_URL == url + "/command" and sv.ISAAC_HEALTH_URL == url + "/health",
          "wrong renderer")
    check(re.fullmatch(r"h01-check-[a-f0-9]{12}", batch), "invalid batch")
    check(json.loads(Path("/release/manifest.json").read_text())["release_id"]
          == data["release"] == f03.RELEASE, "release drift")
    check(data["level"] == "L1" and data["task"] == "circuit" and data["seed"] == 7, "scope drift")
    observe, = [t for t in TASKS["circuit"].tools if t["name"] == "observe"]
    check(data["views"] == observe["parameters"]["properties"]["view"]["enum"], "view drift")
    health = sv._get_json(sv.ISAAC_HEALTH_URL)
    check(health["ready"] and not health.get("scene_owner"), "renderer unavailable")
    base = sv.RUN_ROOT / batch
    base.mkdir(mode=0o700, exist_ok=False)
    panel = FrozenPanel()
    panel.current = data["checks"][0]
    sid = "h01-" + uuid.uuid4().hex
    session = sv.Session(sid, "circuit", 7, "L1", base, panel, None, f03.Journal())
    record = dict(session=sid, input_digest=f03.snapshot(data), release=f03.RELEASE,
                  worker="micius-1", model_requests=0, observations=[], released=False, ok=False)
    try:
        session.switch_scene(claim=True)
        for i, row in enumerate(data["checks"]):
            panel.current = row
            actions = [(row["name"], {})]
            if i == 0:
                actions.extend(("observe", {"view": v, "tag": v}) for v in data["views"])
            for name, args in actions:
                check(sv._get_json(sv.ISAAC_HEALTH_URL)["scene_owner"] == sid, "lease lost")
                result = {"success": True, "observation": {"numeric_readings_available": False}}
                request = panel.capture_request(name, args, result)
                obs = session.send_scene(name, args, result)["observation"]
                frames = f03.validate_response(obs, request)
                files = [f03.frame_record(base, f["image_path"], v)
                         for f, v in zip(frames, f03.views_for(request))]
                record["observations"].append(dict(event=row["event"], name=name, args=args,
                    display_digest=f03.snapshot(panel.scene_state()), frames=files))
        record["ok"] = True
    finally:
        try:
            if sv._get_json(sv.ISAAC_HEALTH_URL).get("scene_owner") == sid:
                check(sv._post_json(sv.ISAAC_CONTROL_URL, dict(type="release_scene",
                      task="circuit", session_id=sid))["accepted"], "release failed")
            record["released"] = sv._get_json(sv.ISAAC_HEALTH_URL).get("scene_owner") != sid
        finally:
            (base / "render.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(batch, len(record["observations"]), "released", record["released"], flush=True)
