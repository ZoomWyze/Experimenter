"""Independent offline check of the original pre-audit 320 controls and 140 summaries."""
from __future__ import annotations

import hashlib
import itertools
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.repository.capture_native_controls import LABS, LEVELS, check, file_hash
from phybench_v2.core.observation import sparse_fault_schedule

RUNS = ROOT / "runs"
SOURCES = RUNS / "wrapup_pre_audit_sources"


def manifest(name, digest):
    folder = RUNS / name
    path = folder / "manifest.json"
    check(file_hash(path) == digest, "Manifest changed")
    return folder, json.loads(path.read_text(encoding="utf-8"))


def controls():
    folder, meta = manifest("native_controls_5ivgoj07",
                            "c7b4739eb0e6c03f90a97e862453e77df3582767390edc5ea17f5d0e42cb7fec")
    for f, value in meta["sources"].items():
        check(file_hash(SOURCES / f) == value, "Snapshot mismatch")
    path = folder / "controls.jsonl"
    check(file_hash(path) == meta["sha256"], "Controls changed")
    keys, counts = set(), Counter()
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            r = json.loads(line)
            task, level, seed = r["task"], r["level"], r["seed"]
            key = task, level, seed
            check(key not in keys, "Duplicate trace")
            keys.add(key)
            prev, sweep = "0" * 64, 0
            for i, step in enumerate(r["steps"]):
                event = dict(step["event"])
                digest = event.pop("event_hash")
                raw = json.dumps(event, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
                check(event["prev_event_hash"] == prev and hashlib.sha256(raw).hexdigest() == digest,
                      "Broken chain")
                prev = digest
                check(event["sequence"] == i and event["action"] == step["action"][0], "Sequence")
                counts["events"] += 1
                if level in ("L2", "L4") and task == "hysteresis_memory_identification":
                    changed = step["before"]["state"]["h"] != step["action"][1][0]
                    expected = changed and sparse_fault_schedule(seed, task, sweep)
                    counts["mismatches"] += int(expected != bool(step["targets"]))
                    counts["stationary"] += int(not changed and bool(step["targets"]))
                    sweep += int(changed)
    check(keys == set(itertools.product(LABS, LEVELS, range(20))), "Missing controls")
    print("Pre-audit trace count", len(keys), dict(counts))


def predictions():
    folder, meta = manifest("v2_blind_science_isb8mbmq",
                            "8fbc49d0248ffd5c02a90e5f1d3970315112277ddf959eac9edc4336fab86055")
    path = folder / meta["predictions_file"]
    check(file_hash(path) == meta["predictions_sha256"], "Results changed")
    check(file_hash(SOURCES / "tools/repository/run_v2_blind_science.py") == meta["script_sha256"],
          "Analysis script changed")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    expected = {(task, seed, level) for task in LABS for seed in range(20)
                for level in (LEVELS if task == "circuit" else
                              [None] if task == "hysteresis_memory_identification" else ["L3"])}
    check(len(rows) == len(expected) == meta["predictions_rows"]
          and {(r["task_id"], r["seed"], r.get("difficulty")) for r in rows} == expected, "Coverage")
    for task in LABS:
        group = [x for x in rows if x["task_id"] == task]
        if task == "circuit":
            for r in group:
                check(r["flagged_targets"]-r["false_positives"] == r["exposed_targets"]-r["missed"]
                      and r["exact_loc"] == (r["false_positives"] == r["missed"] == 0), "Count mismatch")
            print("Circuit rows, exposures, exact exposed episodes", len(group),
                  sum(r["exposed_targets"] for r in group),
                  sum(r["exact_loc"] and r["exposed_targets"] > 0 for r in group))
        elif task == "hysteresis_memory_identification":
            print("History rows, same-history matches", len(group), sum(r["same_history_match"] for r in group))
        else:
            suffix = "ph" if task == "buffer_prep" else "v"
            print(task, len(group), "oracle-only median errors",
                  [median(r[f"l{n}_refit_held_out_rms_{suffix}"] for r in group) for n in (1, 3)])


if __name__ == "__main__":
    controls()
    predictions()
