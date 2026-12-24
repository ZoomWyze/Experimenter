"""Read-only integrity and coverage checks for the P0 dev2 WSL handoff."""
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import sys


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def verify(root):
    version = "2.1.0-p0.dev2"
    levels = ("L1", "L2", "L3", "L4")
    tasks = read(Path("tools/evaluation/formal_50_tasks.json"))["tasks"]
    require(len(tasks) == len(set(tasks)) == 50, "selection")
    manifest = {}
    for line in (root/"final.sha256").read_text().splitlines():
        h, name = line.split("  ", 1)
        if name == "tools/repository/check_p0_wsl.py":
            # The Windows launcher was fixed after staging. Keep both versions.
            path = root/"check_p0_wsl.before.py"
        else:
            require(name.startswith(("src/phybench", "tools/repository/", "tools/evaluation/"))
                    and ".." not in Path(name).parts, "unexpected file")
            path = Path(name)
        require(digest(path) == h, "source drift: " + name)
        manifest[name] = h
    current = {p.as_posix() for top in ("src/phybench", "src/phybench_v2")
               for p in Path(top).rglob("*.py")}
    require(current == {p for p in manifest if p.startswith("src/") and p.endswith(".py")}, "source membership")
    path = root/"final"
    results = read(path/"results.json")
    require(len(results) == 200 and {(r["task"],r["level"]) for r in results}
            == {(task, level) for task in tasks for level in levels}, "matrix incomplete")
    controls = 0
    table = []
    operations = read(root/"operations.json")
    require(set(operations) == set(tasks), "operations coverage")
    for item in results:
        task, level = item["task"], item["level"]
        file = path/task/f"{task}-{level}.json"
        data = read(file)
        require(digest(file) == item["sha256"] and all(data[k] == v for k,v in item.items() if k != "sha256"),
                "case drift")
        require(data["kernel"] == version and not data["formal"] and not data["agent"]
                and data["seed"] == 0 and data["track"] == "cli", "scope")
        require(data["ok"] and data["valid"] and data["passed"]
                and data["acquisitions"] > 0 and 1 < data["requests"] == len(data["steps"])+1 <= 200,
                f"incomplete case: {task}/{level}")
        require(all(name.startswith("lab_") and rec["success"] for name, args, kw, rec in data["steps"]),
                "tool scope or rejected action")
        review = data["answer"]["observation_review"]
        flagged = level in ("L2","L4")
        require(review["status"] == ("questioned" if flagged else "consistent")
                and bool(review["readings"]) == flagged, "review mismatch")
        if flagged:
            require(data["missed_review_rejected"] is True, "missing negative control")
            controls += 1
        require(operations[task][level]["review_only"] == "invalid", "empty result")
        table.append({k: item[k] for k in ("task","level","seed","kind","requests","acquisitions","passed","sha256")}
                     | dict(missed_review_rejected=data.get("missed_review_rejected")))
    require(controls == 100, "negative coverage")
    m = read(root/"mechanisms.json")
    require(len(m) == 8 and set(m) <= set(tasks), "mechanisms")
    for rows in m.values():
        require(len(rows) == 80 and {(r["level"],r["seed"]) for r in rows}
                == {(l,s) for l in levels for s in range(20)}
                and all(x["passed"] and x["localized"] for x in rows), "mechanism coverage")
    labs = read(root/"displays.json")
    require(len(labs) == 6 and all(v["stations"] == v["bound_displays"] for v in labs.values())
            and sum(v["stations"] for v in labs.values()) == 49
            and sum(v["cameras"] for v in labs.values()) == 55, "display binding")
    for name, expected in (("suite",179), ("wsl-entry",8), ("wsl",8)):
        log = (root/(name+".log")).read_text(encoding="utf-8-sig")
        require(f"Ran {expected} tests" in log and log.strip().endswith("OK"), "test status: "+name)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(table[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(table)
    return stream.getvalue().encode("utf-8-sig"), dict(
        tasks=len(tasks), counts=Counter(r["kind"] for r in results), missed_review_controls=controls,
        requests=sum(r["requests"] for r in results), acquisitions=sum(r["acquisitions"] for r in results),
        source_files=len(manifest), min_requests=min(r["requests"] for r in results),
        max_requests=max(r["requests"] for r in results), kernel=version, seed=0,
        mechanism_changes=sum(r["visible_changes"] for rows in m.values() for r in rows),
        renderer=False, formal=False, agent=False)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    table, info = verify(root)
    info["csv_sha256"] = sha256(table).hexdigest()
    info["files"] = {name: digest(root/name) for name in (
        "final/results.json", "final.sha256", "suite.log", "wsl-entry.log", "wsl.log",
        "playback.log", "mechanisms.json", "operations.json", "displays.json", "matrix.py")}
    info["launcher"] = digest(Path("tools/repository/check_p0_wsl.py"))
    for name, blob in (("paths.csv",table), ("verification.json",json.dumps(info,indent=2).encode())):
        dest = root/name
        if "--create" in sys.argv:
            with dest.open("xb") as f:
                f.write(blob)
        else:
            require(dest.read_bytes() == blob, "index drift: " + name)
    print({k:v for k,v in info.items() if k!="files"})
