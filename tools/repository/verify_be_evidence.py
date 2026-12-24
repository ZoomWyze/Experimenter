"""Check archived B–E evidence offline. Success verifies files, never stage admission."""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from phybench_v2.registry import BLOCKED_SC_TASKS, NEEDS_EC_FIX_TASKS, load_formal_50_ids

RUNS = ROOT / "runs"
REM = RUNS / "e_remediation_v2"
LEVELS = ("L1", "L2", "L3", "L4")
HYST = "hysteresis_memory_identification"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path, expected):
    check(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f"Digest mismatch {path}")


def chain(path, count, last=None):
    records = []
    previous = "0" * 64
    for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines()):
        event = json.loads(line)
        actual = event.pop("event_hash")
        encoded = json.dumps(event, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False, allow_nan=False).encode()
        check(event["sequence"] == i and event["prev_event_hash"] == previous
              and hashlib.sha256(encoded).hexdigest() == actual, f"Broken chain {path}:{i}")
        records.append(event["record"])
        previous = actual
    check(len(records) == count and last in (None, previous), f"Bad chain endpoint {path}")
    return records


def matrix():
    with (ROOT / "docs/v2_audit/task_scientific_audit.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))[1:]
    ids = set(load_formal_50_ids())
    check(len(rows) == len(ids) == 50 and {r[0] for r in rows} == ids, "A registry")
    for i, expected in [(9, BLOCKED_SC_TASKS), (10, NEEDS_EC_FIX_TASKS)]:
        check({r[0] for r in rows if r[i] == "C"} == expected, f"Registry column {i}")
    lines = (ROOT / "docs/v2_design/shared_labs_spec.md").read_text(encoding="utf-8-sig")
    cells = [[c.strip().strip(chr(96)).replace("*", "") for c in l.split("|")[1:-1]]
             for l in lines.splitlines() if l.startswith("| ")]
    seen = [c[:4] for c in cells if len(c) >= 4 and c[0] in ids and c[2].startswith("v")]
    check(sorted(seen) == sorted([r[0], r[1], r[2], r[9]+"/"+r[10]] for r in rows),
          "B matrix differs from A snapshot")
    electric = {r[0] for r in rows if r[3].startswith("Lab 1 ")}
    check(len(electric) == 9, "Lab 1 scope")
    print("B: 50 identities and grades matched. G01 status:", dict(Counter(r[12] for r in rows)))
    return electric


def coverage(records, expected):
    keys = [(r["task_id"], r["seed"], r["difficulty"]) for r in records]
    check(len(keys) == len(expected) and set(keys) == expected, "Missing/extra/duplicate run")
    check(all(type(r["passed"]) is bool for r in records), "Missing outcome")


def archives(electric):
    proto = {"circuit", "rc_circuit_fault", HYST, "buffer_prep"}
    follow = set(itertools.product(["buffer_prep"], [20, 35, 38, *range(40, 50)], LEVELS))
    follow.update(itertools.product(["circuit", HYST], range(25), LEVELS))
    for directory, expected in [
        (RUNS / "d_stage_v2", set(itertools.product(proto, range(40), LEVELS))),
        (RUNS / "e_stage_v2", set(itertools.product(electric, range(25), LEVELS))),
        (REM, follow),
    ]:
        m = load(directory / ("remediation_manifest.json" if directory == REM else "run_manifest.json"))
        path = directory / m["events_file"]
        digest(path, m["events_sha256"])
        records = chain(path, m["events_count"])
        coverage(records, expected)
        zero = Counter(r["task_id"] for r in records if r["tool_calls"] == 0)
        print(directory.name, sum(r["passed"] for r in records), "/", len(records),
              "zero calls", dict(zero))
    for key, filename in [
        ("independent_replay", "independent_replay_results.json"),
        ("hysteresis_followup", "hysteresis_independent_replay_results.json"),
        ("g11", "g11_9task_public_dispatch.json"),
        ("g11_acquired_followup", "g11_8task_acquired_followup.json"),
    ]:
        digest(REM / filename, m[key + "_sha256"])
    replay = load(REM / "independent_replay_results.json")
    runs = replay["buffer_prep_replays"] + replay["circuit_matrix_replays"]
    runs += load(REM / "hysteresis_independent_replay_results.json")["replays"]
    coverage(runs, follow)
    check(all(type(r["tool_calls"]) is int and 1 <= r["tool_calls"] <= 100
              and r["passed"] for r in runs), "Follow-up outcome or budget")
    print("Follow-up summaries:", len(runs), "matched, sample traces:",
          len((REM / "stepwise_sample_trace.jsonl").read_text().splitlines()))


def g11(electric):
    m = load(REM / "g11_8task_replay_manifest.json")
    for name, sha in m["sha256_checksums"].items():
        digest(REM / name, sha)
    base = load(REM / "g11_9task_public_dispatch.json")
    cases = {"missing_observation_review", "malformed_observation_review",
             "first_valid_submission_freeze", "valid_format_L1_false_positive",
             "valid_format_duplicate_localization"}
    expected = set(itertools.product(electric, cases))
    expected.add(("phybench_v2_kernel", "over_budget_preserves_scientific_bool"))
    check({(r["task_id"], r["case"]) for r in base} == expected and
          Counter(r["status"] for r in base) == {"passed": 30, "skipped": 16}
          and len({(r["task_id"], r["case"]) for r in base}) == 46, "G11 baseline")
    missing = {(r["task_id"], r["case"]) for r in base if r["status"] == "skipped"}
    extra = chain(REM / "g11_8task_replay_log.jsonl", 16, m["last_event_hash"])
    check({(r["task_id"], r["case"]) for r in extra} == missing, "G11 coverage")
    counts = Counter()
    for r in extra:
        ev = r["evaluation_summary"]
        review = r["submit_payload"]["observation_review"]
        readings = review["readings"]
        duplicate = r["case"] == "valid_format_duplicate_localization"
        check(r["difficulty"] == "L1" and review["status"] == "questioned"
              and len(readings) == 1 + int(duplicate) and readings[0] == readings[-1]
              and r["dispatch_response"]["success"] is True and ev["valid"] is True
              and ev["passed"] is False and "measurement_diagnosis" in ev["failed_gates"],
              "G11 historical record changed")
        counts["other gates failed" if len(ev["failed_gates"]) > 1 else
               "L1 duplicate confounded" if duplicate else "single L1 diagnosis only"] += 1
    print("G11 supplemental cases:", dict(counts))
    print("Archive integrity only. G11 unproven. F NO-GO.")


if __name__ == "__main__":
    tasks = matrix()
    archives(tasks)
    g11(tasks)
