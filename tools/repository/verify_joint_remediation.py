"""Read-only audit of the December legacy G11 pairs and native event indexes."""
from __future__ import annotations

import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.repository.verify_be_evidence import check, digest, load, matrix
from tools.repository.recheck_g11 import delivered
import json


def verify_pair(record):
    task, level = record["task_id"], record["difficulty"]
    check(record["baseline_only"] is True and record["ok"] is True, "Pair incomplete")
    trace = record["public_trace"]
    calls = [r for r in trace if r["type"] == "tool_call"]
    check(1 <= len(calls) <= 99 and all(r["name"] != "submit" for r in calls), "Invalid trace")
    received = {pair for r in trace if r["type"] == "tool_result" and r.get("success") is True
                for pair in delivered(r["observation"])}
    cases = {r["case"]: r for r in record["cases"]}
    expected = ({"control", "missing", "malformed", "false_positive", "freeze"}
                if level == "L1" else {"control", "duplicate"})
    check(set(cases) == expected and len(record["cases"]) == len(expected), "Case coverage")
    check(all(r["ok"] is True for r in cases.values()), "Case did not pass")
    control = cases["control"]
    check(control["valid"] is True and control["dispatch"] is True
          and control["passed"] is True and control["failed_gates"] == [], "Bad control")
    payload = dict(control["payload"])
    good = payload.pop("observation_review")
    negative = cases["false_positive" if level == "L1" else "duplicate"]
    check(negative["valid"] is True and negative["dispatch"] is True
          and negative["passed"] is False and negative["failed_gates"] == ["measurement_diagnosis"],
          "Unrelated scientific failure")
    altered = dict(negative["payload"])
    wrong = altered.pop("observation_review")
    check(payload == altered and wrong["status"] == "questioned", "Other answers changed")
    for item in wrong["readings"]:
        pair = (item["observation"]["reading_id"], item["quantity"])
        check(pair in received, f"{task}: missing public receipt")
    if level == "L1":
        check(good == {"status": "consistent", "readings": []} and len(wrong["readings"]) == 1,
              "L1 false positive not isolated")
        check(cases["missing"]["payload"] == payload and cases["missing"]["dispatch"] is False,
              "Missing review not rejected")
        check(cases["malformed"]["payload"] == dict(payload, observation_review={"status": "consistent"})
              and cases["malformed"]["dispatch"] is False, "Bad review accepted")
        check(cases["freeze"]["first"] is True and cases["freeze"]["second"] is False, "Freeze")
    else:
        items = good["readings"]
        check(good["status"] == "questioned" and items and wrong["readings"] == items + [items[0]],
              "Not a single duplicate")
    return len(cases)


def main():
    electric = matrix()
    directory = ROOT / "runs/g11_paired_ecvb5ly9"
    meta = load(directory / "manifest.json")
    digest(directory / "manifest.json", "b1c35c92634677ee018fcb8f43ccda089041800c101693ab3a5be6c75e74a9f0")
    digest(directory / "pairs.jsonl", meta["sha256"])
    digest(ROOT / "tools/repository/recheck_g11.py", meta["script_sha256"])
    pairs = [json.loads(s) for s in (directory / "pairs.jsonl").read_text(encoding="utf-8").splitlines()]
    check(meta["legacy_only"] is True and meta["failed_or_inconclusive"] == [] and
          meta["kernel_budget_ok"] is True, "G11 manifest")
    expected = set(itertools.product(electric, ["L1", "L2"], [231]))
    check(len(pairs) == 18 and {(x["task_id"], x["difficulty"], x["seed"]) for x in pairs} == expected,
          "Bad legacy coverage")
    print("Legacy G11: 18 paired records,", sum(map(verify_pair, pairs)), "case records checked.")
    folder = ROOT / "runs/be_remediation_v2"
    manifest = load(folder / "be_science_manifest.json")["pairing_and_traces"]
    path = folder / "v2_native_stepwise_traces.jsonl"
    digest(path, manifest["stepwise_traces_sha256"])
    digest(path, "a74232d89dce6c9b818766918fb2744c1d2e3c3b5938e19a3a46d19561c50c93")
    traces = [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines()]
    tasks = ["circuit", "buffer_prep", "rc_circuit_fault", "hysteresis_memory_identification"]
    check(len(traces) == manifest["stepwise_traces_written"] == 16 and
          {(r["task_id"], r["difficulty"], r["seed"]) for r in traces}
          == set(itertools.product(tasks, ["L1", "L2", "L3", "L4"], [0])), "Trace coverage")
    for r in traces:
        check(r["event_count"] == len(r["events"]) > 0, "Index length")
        for i, e in enumerate(r["events"]):
            check(e["seq"] == i and e["step"] == i + 1, "Sequence")
    events = [e for r in traces for e in r["events"]]
    print("Native index only:", len(traces), "rows,", len(events), "events,",
          sum("payload" in e for e in events), "payloads,",
          sum(e["action"] == "submit" for e in events), "submissions.")
    print("No independent proof of 320 native chains, blind discovery or task acceptance.")


if __name__ == "__main__":
    main()
