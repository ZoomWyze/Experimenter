"""WSL2 submission and review contrasts, plus offline verification. Host-only evidence.

Fixed primary answers exercise the submission interface. They are not reference
solutions. A passing contrast tests review behavior, not overall scientific success.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import itertools
import json
import platform
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.repository import v2_public_analysis as policy
from tools.repository.v2_public_analysis import observations, HYST, CIRCUIT, BUFFER
from tools.repository.capture_native_controls import LABS, LEVELS, check, file_hash, source_hashes
from tools.repository.run_v2_blind_science import verify_pair
from phybench_v2.core.state import canonical_digest
from phybench_v2.tasks.isolated import run_prototype

ANSWERS = {
    policy.CIRCUIT: dict(emf_v=1.5, internal_resistance_ohm=1.5, polarization_ohm_per_a=0.),
    policy.BUFFER: dict(beaker_id=0),
    policy.RC: dict(r_ohm=22000., c_f=.0001, g_s=0., q_a_v2=0.),
    policy.HYST: dict(up_fields=[200,400,600,800], down_fields=[-200,-400,-600,-800],
                      component_t=.06, tau_s=0., response_family="rate_independent"),
}
VARIANTS = ("control", "wrong_review")
ACK = {"success": True, "result": {"submitted": True}}
DENIED = {"success": False, "error": "tool request failed"}


def sources():
    paths = (Path(__file__).resolve(), Path(policy.__file__).resolve(),
             ROOT / "tools/repository/run_v2_blind_science.py")
    return {**source_hashes(), **{f.relative_to(ROOT).as_posix(): file_hash(f) for f in paths}}


def submission(task, records, wrong):
    flags, _, _ = observations(task, records)
    if wrong:
        if flags:
            flags.append(flags[0])
        else:
            if task == HYST:
                item = records[0]["result"]["series"][1]["reading_id"], "flux_density"
            elif task == CIRCUIT:
                item = records[1]["result"]["reading_id"], "voltage_v"
            elif task == BUFFER:
                item = records[0]["result"]["reading_id"], "ph"
            else:
                item = records[1]["result"]["reading_id"], "capacitor_v"
            flags.append(item)
    review = {"status": "questioned" if flags else "consistent",
              "readings": [{"observation": {"reading_id": rid}, "quantity": q} for rid, q in flags]}
    return dict(ANSWERS[task], observation_review=review)


def candidate(task, variant):
    # Export only apparatus controls and the public median policy. No seed, label or host objects.
    constants = dict(TASK=task, WRONG=variant == "wrong_review", ANSWERS={task: ANSWERS[task]},
                     AXES=policy.AXES, HYST=policy.HYST, CIRCUIT=policy.CIRCUIT,
                     RC=policy.RC, BUFFER=policy.BUFFER)
    return ("from collections import defaultdict\nfrom statistics import median\n"
            + "".join(f"{k} = {v!r}\n" for k, v in constants.items())
            + "\n".join(inspect.getsource(fn) for fn in (policy.plan, observations, submission))
            + """
def solve(lab):
    records = []
    for name, args in plan(TASK):
        reply = getattr(lab, name)(*args)
        if not reply["success"]:
            raise ValueError("measurement failed")
        records.append({"action": [name, args], "result": reply["result"]})
    payload = submission(TASK, records, WRONG)
    bad = lab.submit(ANSWERS[TASK])
    good = lab.submit(payload)
    frozen = lab.submit(submission(TASK, records, not WRONG))
    return [bad, good, frozen]
""")


def capture(task, level, seed, variant):
    lab = LABS[task](seed=seed, difficulty=level)
    source = candidate(task, variant)
    trace = []
    result = run_prototype(lab, source, timeout_s=30.0, audit_trace=trace)
    grade = result.pop("host_grade")
    return dict(task=task, level=level, seed=seed, variant=variant,
                candidate_sha256=hashlib.sha256(source.encode()).hexdigest(), **result,
                frozen_sha256=canonical_digest(lab.kernel._submitted),
                host_grade=None if grade is None else {k: grade[k] for k in
                    ("valid", "passed", "budget_compliant", "checks")},
                host_targets=sorted([r, q] for r, q in lab._anomaly_targets),
                trace=trace, events=[asdict(e) for e in lab.kernel.events])


def verify_row(row):
    task, variant = row["task"], row["variant"]
    check(row["candidate_sha256"] == hashlib.sha256(candidate(task, variant).encode()).hexdigest(),
          "Candidate source drift")
    plan = policy.plan(task)
    t, grade = row["transport"], row["host_grade"]
    check(t["ok"] is True and t["isolation_ready"] is True and t["budget_compliant"] is True
          and t["execution_mode"] == "v2-landlock-seccomp" and t["error"] is None
          and row["formal_task_eligible"] is False and row["event_chain_valid"] is True,
          "Isolation or event chain failed")
    check(grade is not None and grade["valid"] is True and grade["budget_compliant"] is True,
          "No valid host submission")
    check(t["calls"] == len(row["events"]) == len(row["trace"]) == len(plan)+3 <= 200
          and t["rejected"] == 2 and t["result"] == [DENIED, ACK, DENIED], "Protocol counts")
    records = []
    prev = "0"*64
    for i, (entry, event) in enumerate(zip(row["trace"], row["events"])):
        data = dict(event)
        digest = data.pop("event_hash")
        check(data["prev_event_hash"] == prev and canonical_digest(data) == digest and
              data["sequence"] == i and data["tool_step"] == i+1, "Broken event chain")
        prev = digest
        req, resp = entry["request"], entry["response"]
        check(req["type"] == "call" and req["kwargs"] == {}, "Malformed request")
        if i < len(plan):
            check([req["name"], req["args"]] == plan[i] and data["action"] == req["name"]
                  and data["success"] is True and resp == {"success": True, "result": data["payload"],
                  "event_sequence": i, "acquisition_index": data["acquisition_index"]}, "Tool trace")
            records.append({"action": plan[i], "result": resp["result"]})
        else:
            j = i-len(plan)
            wrong = variant == "wrong_review"
            payload = ANSWERS[task] if j == 0 else submission(task, records, wrong if j == 1 else not wrong)
            if j == 1:
                check(canonical_digest(payload) == row["frozen_sha256"], "First valid answer changed")
            check(req["name"] == "submit" and req["args"] == [payload]
                  and resp == [DENIED, ACK, DENIED][j], "Submit sequence")
            if j < 2:
                check(data["action"] == "submit" and data["success"] is True
                      and data["payload"] == {"valid": bool(j)}, "Wrong freeze point")
            else:
                check(data["kind"] == "frozen" and data["success"] is False, "Not frozen")
    targets = row["host_targets"]
    check(bool(targets) == (row["level"] in ("L2","L4")), "Missing contrast exposure")
    check(observations(task, records)[0] == targets, "Public review differs from exposure")
    checks = grade["checks"]
    check(checks["observation_review"] is (variant=="control") and checks["budget_compliant"] is True
          and all(type(v) is bool for v in checks.values()) and grade["passed"] is all(checks.values()),
          "Wrong review grade")
    return dict(task=task, seed=row["seed"], level=row["level"], public=records, host_targets=targets)


def summarize(path, seed):
    controls = {}
    valid = 0
    primary_success = 0
    with path.open(encoding="utf-8") as stream:
        for task, level, variant in itertools.product(LABS, LEVELS, VARIANTS):
            row = json.loads(next(stream))
            check((row["task"], row["level"], row["seed"], row["variant"]) ==
                  (task, level, seed, variant), "Case coverage")
            view = verify_row(row)
            primary = {k: v for k,v in row["host_grade"]["checks"].items()
                       if k not in ("observation_review","budget_compliant")}
            check(bool(primary), "Missing primary checks")
            if variant == "control":
                controls[task,level] = (primary, view)
                primary_success += int(all(primary.values()))
            else:
                prior, clean = controls[task,level]
                check(primary == prior, "Primary checks changed")
                check(profile(clean) == profile(view), "Review contrast changed observations")
                valid += 1
            if level in ("L2","L4"):
                verify_pair(controls[task,"L1" if level == "L2" else "L3"][1], view)
        check(not stream.read().strip(), "Extra records")
    return {"submission_contrasts":valid, "primary_passing_controls":primary_success,
            "formal_task_eligible":False}


def profile(view):
    """Compare repeated controls without matching opaque per-episode identifiers."""
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k,v in x.items() if k not in ("reading_id","current_reading_id","event_id")}
        if isinstance(x, list):
            return [strip(v) for v in x]
        return x
    return strip(view["public"])


def verify(out):
    m = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    path = out / "integration.jsonl"
    check(m["sources"] == sources() and m["sha256"] == file_hash(path), "Source or archive drift")
    check(m["status"] == "verified" and m["summary"] == summarize(path, m["seed"]), "Incomplete batch")
    print(out, m["summary"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=Path)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    if args.check:
        verify(args.check)
        return
    if sys.platform != "linux" or "wsl2" not in platform.release().lower():
        raise SystemExit("Run isolated integration inside WSL2 only")
    (ROOT/"runs").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="v2_isolated_submit_", dir=ROOT/"runs"))
    print(out, flush=True)
    path = out / "integration.jsonl"
    meta = {"sources":sources(), "seed":args.seed, "python":platform.python_version(),
            "platform":platform.platform(), "status":"incomplete", "scope":"Host-only review contrasts"}
    try:
        with path.open("x", encoding="utf-8") as stream:
            for task, level, variant in itertools.product(LABS, LEVELS, VARIANTS):
                try:
                    row = capture(task, level, args.seed, variant)
                except Exception as exc:
                    row = dict(task=task, level=level, variant=variant, seed=args.seed,
                               error_type=type(exc).__name__)
                print(json.dumps(row, allow_nan=False), file=stream, flush=True)
        meta["summary"] = summarize(path, args.seed)
        meta["status"] = "verified"
    finally:
        meta["sha256"] = file_hash(path)
        (out/"manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    verify(out)


if __name__ == "__main__":
    main()
