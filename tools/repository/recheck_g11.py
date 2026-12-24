"""Paired public-submit regression for the nine legacy tasks, WSL2 only.

Clone a single pre-submit lab per contrast. No copy of an answer between episodes,
no privileged target selection, no claims of v2 task integration or blind discovery.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import platform
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
QUANTITY = {
    "circuit": "voltage_v",
    "rc_circuit_fault": "capacitor_v",
    "hysteresis_memory_identification": "flux_density",
    "electrochemical_impedance_identification": "z_real",
    "ammeter_calibration_fault": "deflection_div",
    "opamp_distortion_diagnosis": "output_fundamental_v",
    "battery_polarization_diagnosis": "ocv_v",
    "hall_transport_identification": "transverse_mv",
    "resistivity_interface_identification": "voltage_mv",
}


def delivered(value):
    if isinstance(value, list):
        for child in value:
            yield from delivered(child)
    elif isinstance(value, dict):
        rid = value.get("reading_id")
        if isinstance(rid, str) and rid:
            instrument = value.get("instrument")
            if isinstance(instrument, str) and value.get("value") is not None:
                yield (rid, instrument)
            if value.get("voltage_v") is not None:
                yield (rid, "voltage_v")
        for child in value.values():
            yield from delivered(child)


def variants(level, payload, receipts, preferred):
    review = payload["observation_review"]
    entries = review["readings"]
    if level == "L1":
        if review != {"status": "consistent", "readings": []}:
            raise ValueError("L1 control must be clean")
        choices = sorted(pair for pair in receipts if pair[1] == preferred)
        if not choices:
            raise ValueError("No matching public reading")
        rid, quantity = choices[0]
        wrong = [{"observation": {"reading_id": rid}, "quantity": quantity}]
        yield "missing", {k: v for k, v in payload.items() if k != "observation_review"}
        yield "malformed", dict(payload, observation_review={"status": "consistent"})
        case = "false_positive"
    else:
        if review["status"] != "questioned" or not entries:
            raise ValueError("L2 requires a nonempty correct localization")
        if any((item["observation"].get("reading_id"), item["quantity"]) not in receipts
               for item in entries):
            raise ValueError("Unverified public reading")
        wrong = entries + [copy.deepcopy(entries[0])]
        case = "duplicate"
    yield case, dict(payload, observation_review={"status": "questioned", "readings": wrong})


def isolated_failure(result):
    return (result["dispatch"] is True and result["valid"] is True
            and result["passed"] is False and result["failed_gates"] == ["measurement_diagnosis"])


class DraftReady(Exception):
    pass


def draft(mod, lab, isolation):
    original = isolation.dispatch

    def intercept(tools, request):
        if request["name"] == "submit":
            if request["args"] or getattr(tools["submit"], "__self__", None) is not lab:
                raise ValueError("Unexpected submit target")
            raise DraftReady(copy.deepcopy(request["kwargs"]))
        return original(tools, request)

    try:
        with patch.object(isolation, "dispatch", intercept):
            mod.reference_solve(lab)
    except DraftReady as ready:
        return ready.args[0]
    raise RuntimeError("Reference did not use public submit")


def submit(isolation, lab, payload):
    return isolation.dispatch(isolation.public_tools(lab), {
        "name": "submit", "args": [], "kwargs": copy.deepcopy(payload)
    })["success"]


def trial(mod, isolation, lab, payload, case):
    branch = copy.deepcopy(lab)
    accepted = submit(isolation, branch, payload)
    record = {"case": case, "payload": payload, "dispatch": accepted}
    if case in ("missing", "malformed"):
        record["ok"] = accepted is False and branch.submitted_answer is None
        return record
    if accepted is not True or branch.submitted_answer is None:
        return dict(record, ok=False)
    frozen = copy.deepcopy(branch.submitted_answer)
    ev = mod.evaluate_episode(branch, copy.deepcopy(frozen))
    record.update(valid=ev.get("valid"), passed=ev.get("passed"), failed_gates=ev.get("failed_gates"))
    if case == "control":
        record["ok"] = (ev.get("valid") is True and ev.get("passed") is True
                        and not ev.get("failed_gates"))
    else:
        record["ok"] = isolated_failure(record)
    return record


def run_pair(task, level, seed, directory, log):
    from phybench.robot_free import isolation
    mod = importlib.import_module("phybench.tasks." + task + ".robot_free")
    lab = mod.create_lab(seed=seed, output_dir=directory, difficulty=level)
    payload = draft(mod, lab, isolation)
    trace = isolation.sanitize_public(list(lab.transcript))
    log["public_trace"] = trace
    calls = sum(row.get("type") == "tool_call" for row in trace)
    if lab.submitted_answer is not None or not 1 <= calls <= 199:
        raise ValueError("Invalid pre-submit state or budget")
    receipts = {pair for row in trace if row.get("type") == "tool_result"
                and row.get("success") is True and row.get("name") != "submit"
                for pair in delivered(row.get("observation"))}
    control = trial(mod, isolation, lab, payload, "control")
    log["cases"] = [control]
    if not control["ok"]:
        return False
    for case, altered in variants(level, payload, receipts, QUANTITY[task]):
        result = trial(mod, isolation, lab, altered, case)
        log["cases"].append(result)
        if case == "false_positive":
            branch = copy.deepcopy(lab)
            tools = isolation.public_tools(branch)
            first = isolation.dispatch(tools, {"name": "submit", "args": [], "kwargs": copy.deepcopy(payload)})["success"]
            frozen = copy.deepcopy(branch.submitted_answer)
            second = isolation.dispatch(tools, {"name": "submit", "args": [], "kwargs": copy.deepcopy(altered)})["success"]
            log["cases"].append({"case": "freeze", "first": first, "second": second,
                                 "ok": first is True and frozen is not None and second is False
                                 and branch.submitted_answer == frozen})
    return all(r["ok"] for r in log["cases"])


def main():
    if sys.platform != "linux" or "wsl2" not in platform.release().lower():
        raise SystemExit("Run numerical checks inside WSL2 only")
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=231)
    args = parser.parse_args()
    from phybench_v2.core.observation import build_result_only_outcome
    budget = build_result_only_outcome(primary_checks={"main": True}, budget_compliant=False,
                                       observation_review_result={"valid": True, "passed": True})
    ok = budget["scientific_result_correct"] is True and budget["passed"] is False
    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="g11_paired_", dir=runs))
    path = out / "pairs.jsonl"
    print(out)
    failures = []
    with path.open("x", encoding="utf-8") as stream:
        for task in QUANTITY:
            for level in ("L1", "L2"):
                log = {"task_id": task, "difficulty": level, "seed": args.seed, "ok": False,
                       "baseline_only": True}
                try:
                    with tempfile.TemporaryDirectory() as td:
                        log["ok"] = run_pair(task, level, args.seed, td, log)
                except Exception as exc:
                    log["error_type"] = type(exc).__name__
                if not log["ok"]:
                    failures.append([task, level])
                print(json.dumps(log, ensure_ascii=False, allow_nan=False), file=stream, flush=True)
    manifest = {"legacy_only": True, "failed_or_inconclusive": failures, "kernel_budget_ok": ok,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "python": platform.python_version(), "kernel": platform.release()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Failed or inconclusive:", failures, "kernel budget:", ok)
    return int(bool(failures) or not ok)


if __name__ == "__main__":
    raise SystemExit(main())
