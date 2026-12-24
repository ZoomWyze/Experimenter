"""Compare independent development executions, ignoring only session-specific opaque IDs."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys


def require(cond, reason):
    if not cond:
        raise ValueError(reason)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized(trace):
    ids = {}
    episode = None
    for step in trace:
        if "display" in step:
            event = step["display"]
            require(event["episode_id"] and event["event_id"], "empty identity")
            episode = episode or event["episode_id"]
            require(event["episode_id"] == episode, "mixed sessions")
            ids[event["episode_id"]] = "session"
            for key in [event["event_id"], *(ch["reading_id"] for ch in event["channels"])]:
                require(key not in ids and key, "duplicate event or reading")
                ids[key] = str(len(ids))
    def clean(value):
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()}
        if isinstance(value, list):
            return [clean(v) for v in value]
        if isinstance(value, str):
            return ids.get(value, value)
        return value
    return clean(trace)


def paired_displays(path):
    """Derive changed channels independently before consulting private labels."""
    cases = {}
    for line in path.read_bytes().splitlines():
        row = json.loads(line)
        if not row["wrong_review"]:
            cases[row["seed"], row["level"]] = row
    counts = Counter()
    for seed in range(20):
        for clean, test in (("L1", "L2"), ("L3", "L4")):
            x, y = cases[seed, clean], cases[seed, test]
            require([a[:2] for a in x["trace"]] == [a[:2] for a in y["trace"]], "actions differ")
            require(len(x["events"]) == len(y["events"]), "event counts differ")
            changed = set()
            for e, f in zip(x["events"], y["events"]):
                require(e["acquisition_index"] == f["acquisition_index"] and
                        len(e["channels"]) == len(f["channels"]), "acquisition mismatch")
                for c, d in zip(e["channels"], f["channels"]):
                    require(all(c[k] == d[k] for k in ("quantity", "unit", "view")), "channel mismatch")
                    if (c["value"], c["status"]) != (d["value"], d["status"]):
                        changed.add((d["reading_id"], d["quantity"]))
                    counts["channels"] += 1
            require(not x["targets"] and changed and len(y["targets"]) == len(changed)
                    and changed == set(map(tuple, y["targets"])), "display delta mismatch: " + path.stem)
            counts["changes"] += len(changed)
            counts["pairs"] += 1
    return counts


def verify(root, *, all_seeds=False):
    matrix = root / "verified"
    summary = json.loads((matrix / "summary.json").read_bytes())
    manifest = json.loads((root / "kernel/manifest.json").read_bytes())
    for name, digest in manifest["files"].items():
        require(sha(Path(name)) == sha(root / "kernel/snapshot" / name) == digest, "drift: " + name)
    lines = (root / "shanghai.jsonl").read_text(encoding="utf-8-sig").splitlines()
    info = json.loads(lines[0])
    extension = root / "shanghai-1-19.jsonl.gz"
    if all_seeds:
        with gzip.open(extension, "rt", encoding="utf-8") as fh:
            require(json.loads(next(fh)) == info, "extension release drift")
            lines.extend(fh.read().splitlines())
    require(info["source"] == summary["kernel_and_controls"] and info["release"] == manifest["release_id"]
            and not info["formal"] and not info["model_enabled"] and info["tasks"] == 50, "release mismatch")
    tasks = json.loads(Path("tools/evaluation/formal_50_tasks.json").read_bytes())["tasks"]
    require(len(tasks) == 50 and set(tasks) == set(summary["tasks"]), "selection mismatch")
    stats = {}
    expected = {}
    for task in tasks:
        metadata = summary["tasks"][task]
        group = stats.setdefault(metadata["wave"], Counter())
        group["tasks"] += 1
        path = matrix / (task + ".jsonl")
        require(sha(path) == metadata["sha256"] and not metadata["errors"], "evidence mismatch")
        pending = {(seed, level, wrong) for seed in range(20) for level in ("L1","L2","L3","L4")
                   for wrong in ([False, True] if seed == 0 else [False])}
        for line in path.read_bytes().splitlines():
            row = json.loads(line)
            key = row["seed"], row["level"], row["wrong_review"]
            require(row["task"] == task and key in pending, "case mismatch")
            pending.remove(key)
            group["negative" if row["wrong_review"] else "controls"] += 1
            if not row["wrong_review"] and row["targets"]:
                group[row["level"] + "_exposed"] += 1
            if row["wrong_review"] or (row["seed"] and not all_seeds):
                continue
            parts = []
            for action, args, receipt in row["trace"]:
                part = dict(action=action, result=receipt["result"])
                if receipt.get("acquisition_index") is not None:
                    part["display"] = row["events"][receipt["acquisition_index"]]
                parts.append(part)
            expected[task, row["level"], row["seed"]] = normalized(parts)
        require(not pending, "missing case")
    for line in lines[1:]:
        r = json.loads(line)
        key = r["task"], r["level"], r["seed"]
        require(r["native_v2"] and key in expected, "server scope")
        require(normalized(r["history"]) == expected.pop(key), "server drift " + str(key))
        group = stats[summary["tasks"][r["task"]]["wave"]]
        group["server_matched"] += 1
        group["server_events"] += sum("display" in s for s in r["history"])
    require(not expected, "missing server results")
    result = dict(runtime=info, groups=stats, server_sha256=sha(root / "shanghai.jsonl"),
                  matrix_sha256=sha(matrix / "summary.json"), formal_freeze=False)
    if all_seeds:
        result["extension_sha256"] = sha(extension)
    return result


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]), all_seeds="--all-seeds" in sys.argv[2:]), indent=2))
