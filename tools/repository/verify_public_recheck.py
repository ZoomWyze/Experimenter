"""Verify pre-audit public recheck archives, without executing any archived source."""
from __future__ import annotations

import itertools
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.repository.capture_native_controls import LABS, LEVELS, check, compare, file_hash, verify_steps
from tools.repository.run_v2_blind_science import summarize

RUNS = ROOT / "runs"
SNAP = RUNS / "public_recheck_pre_audit_sources"
BATCHES = [
    ("native_controls_nvr147di", "311b00c3ff52602d5749d96d4fb270852b3c2b823a9ca8a774b9ff198a99b1a9"),
    ("v2_public_science_e7q2b3bl", "176f345952f33c219a56ba559f6f496ecd7cadf5f8ede08a2745742294af9cc0"),
    ("v2_public_science_p_gfru4b", "3ea653847ed80085670f289814a175607b6c41c2c20763d135d68d3355277182"),
]


def main():
    total = Counter()
    profiles = {}
    for i, (folder, digest) in enumerate(BATCHES):
        mpath = RUNS / folder / "manifest.json"
        check(file_hash(mpath) == digest, "Manifest changed")
        meta = json.loads(mpath.read_text(encoding="utf-8"))
        for name, value in meta["sources"].items():
            check(file_hash(SNAP / name) == value, "Archived source mismatch")
        path = mpath.with_name("per_seed_predictions.jsonl" if i else "controls.jsonl")
        check(file_hash(path) == meta["sha256"], "Unexpected data digest")
        if not i:
            with path.open(encoding="utf-8") as stream:
                for task, seed in itertools.product(LABS, range(20)):
                    rows = {}
                    for level in LEVELS:
                        row = json.loads(next(stream))
                        check((row["task"], row["seed"], row["level"]) == (task, seed, level), "Coverage")
                        verify_steps(row)
                        rows[level] = row
                        total["controls"] += 1
                        total["events"] += len(row["steps"])
                    for a, b in (("L1", "L2"), ("L3", "L4")):
                        check(len(compare(rows[a], rows[b])) >= 2, "Exposure")
                check(not stream.read().strip(), "Extra controls")
            continue
        seeds = list(range(20) if i == 1 else range(100, 120))
        check(meta["seeds"] == seeds, "Unexpected split")
        summary = summarize(path, seeds)
        for task in LABS:
            for level in LEVELS:
                counts = summary[task][level]
                counts.pop("distinct_display_profiles")
                total.update(counts)
        check(summary == meta["summaries"], "Summary mismatch")
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                p = row["prediction"]
                profiles.setdefault((row["task"], row["level"]), set()).add(
                    tuple(p["train"] + p["held_out"]))
    print("Historical batches", dict(total))
    for task in LABS:
        print(task, "distinct median curves across 40 seeds", [len(profiles[task,l]) for l in LEVELS])


if __name__ == "__main__":
    main()
