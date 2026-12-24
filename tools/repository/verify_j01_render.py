"""Link the Shanghai capture archive to immutable native acquisitions, including page provenance."""
from pathlib import Path
import json
import sys
from PIL import Image, ImageStat

from tools.repository import f03_capture as f03
from tools.repository.j01_render import project, scan_projection


def inspect(root):
    records = {}
    for name in ("shanghai", "scan"):
        lines = (root / (name + ".jsonl")).read_text(encoding="utf-8-sig").splitlines()
        if name == "shanghai":
            info = json.loads(lines.pop(0))
        for line in lines:
            case = json.loads(line)
            records[case["task"], case["level"]] = case
    plan = json.loads(Path("tools/repository/j_controls.json").read_bytes())
    paths = sorted(root.glob("j01-*/worker*/*/*/**/capture.json"))
    report, failures, sessions, received = [], [], set(), {}
    for path in paths:
        data = json.loads(path.read_bytes())
        task, level = data["task"], data["level"]
        check = f03.require
        check(data["released"] and data["session"] not in sessions, "unreleased or repeated session")
        sessions.add(data["session"])
        check(data["native_release"] == info["release"] and data["release"] == f03.RELEASE and
              data["seed"] == 0 and not data["formal_evaluation"] and data["model_requests"] == 0, "scope drift")
        if task in ("photoelectric_effect_identification", "calorimeter_fault_diagnosis"):
            overlay = f03.digest(Path("tools/repository/j01_native_scene.py").read_bytes())
            check(data["isolated"] and data["overlay"] == overlay, "isolated renderer drift")
            details = json.loads((root / path.relative_to(root).parts[0] / "preflight.log").read_bytes().splitlines()[-1])
            check(details["overlay"] == overlay and details["gpu"] == data["worker"] + 4, "GPU assignment drift")
        if not data["ok"]:
            failures.append(str(path.relative_to(root)))
            continue
        source = records[task, level]
        page = data.get("page", 0)
        key = (task, level, page)
        check(key not in received, "duplicate successful page")
        if task == "double_slit_geometry_identification":
            state, aliases = scan_projection(source["history"])
            check(source["history"] == data["history"] and aliases == data["intensity_aliases"], "alias drift")
        else:
            item = next(step for step in source["history"] if "display" in step)
            check(item["display"] == data["event"] and item["result"] == data["receipt"], "source drift")
            args = next(a for n, a in plan[task]["actions"] if n == item["action"])
            state = project(task, item, args, page)
        check(state == data["state"] and f03.snapshot(state) == data["digest"], "display drift")
        received[key] = data
        check([f["view"] for f in data["frames"]] == data["views"] and len(set(data["views"])) == len(data["views"]), "views")
        check(len(list((path.parent / "frames").glob("*.png"))) == len(data["frames"]), "extra frame")
        for frame in data["frames"]:
            src = path.parent / frame["file"]
            check(f03.frame_record(path.parent, src, frame["view"]) == frame, "image drift")
            with Image.open(src) as im:
                check(im.mode in ("RGB", "RGBA") and im.format == "PNG", "format")
                im.load()
                check(max(ImageStat.Stat(im.convert("RGB")).stddev) > 1, "blank")
            report.append(dict(task=task, level=level, page=page, view=frame["view"],
                               path=src.relative_to(root).as_posix(), sha256=frame["sha256"]))
    tasks = sorted({t for t, _, _ in received})
    for t in tasks:
        for level in f03.LEVELS:
            first = received[t, level, 0]
            for idx in range(first.get("pages", 1)):
                check(received[t, level, idx]["views"] == first["views"], "incomplete paging")
            if t == "powder_lattice_identification":
                peaks = [r["value"] for i in range(first.get("pages", 1))
                         for r in received[t, level, i]["state"]["displayed"]]
                check(peaks == first["receipt"]["peaks_deg"], "incomplete scan")
    return dict(sessions=len(sessions), tasks=tasks, failed=failures, successful=len(received),
                frames=len(report), receipt_only=True, model_inputs_verified=False, records=report)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    report = inspect(root)
    (root / "render-index.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print({k:v for k,v in report.items() if k!="records"})
