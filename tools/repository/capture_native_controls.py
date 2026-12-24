"""WSL2 fixed-action physical controls and offline archive verification.

Host-private diagnostics only. No answers are submitted. Not a policy evaluation,
mechanism fit, G01 signature, or task acceptance test.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import platform
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from phybench_v2.core.state import canonical_digest
from phybench_v2.tasks.buffer_prep import BufferPrepV2Lab
from phybench_v2.tasks.circuit import CircuitV2Lab
from phybench_v2.tasks.hysteresis_memory_identification import HysteresisV2Lab
from phybench_v2.tasks.rc_circuit_fault import RCCircuitFaultV2Lab

LABS = {"circuit": CircuitV2Lab, "buffer_prep": BufferPrepV2Lab,
        "rc_circuit_fault": RCCircuitFaultV2Lab,
        "hysteresis_memory_identification": HysteresisV2Lab}
LEVELS = ("L1", "L2", "L3", "L4")
PLANS = {
    "circuit": [[name, args] for load in (10, 2, 10, 6, 20, 4, 10, 12, 8, 5, 10, 16, 3, 9, 7, 10)
                for name, args in [("set_rheostat", [load]), ("close_switch", []), ("open_switch", [])]],
    "buffer_prep": ([["prepare_beaker", []], ["settle", []], ["settle", []]]
                    + [[name, args] for vol in (4, 4, 4, 4, 4)
                       for name, args in [("add_titrant", [vol]), ("settle", []), ("settle", [])]]) * 2,
    "rc_circuit_fault": [["reset_capacitor", []], ["wait_and_measure", [1]],
                         ["wait_and_measure", [1]], ["wait_and_measure", [2]],
                         ["wait_and_measure", [4]], ["wait_and_measure", [2]]] * 4,
    "hysteresis_memory_identification": [["ramp_field", [h, t]] for h, t in
        [(1800, 1), (0, 1), (-1800, 1), (0, 1), (1800, 5), (0, 1), (0, 5), (-1800, 5)]] * 2 + [["hold_field", [1.]], ["ramp_field", [1800, 1.]],
                                                    ["ramp_field", [-1800, 1.]]],
}


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_hashes():
    paths = [Path(__file__).resolve(), *sorted((ROOT / "src/phybench_v2").rglob("*.py"))]
    paths += [ROOT / "src/phybench/robot_free" / name
              for name in ("candidate_worker.py", "candidate_sandbox.py")]
    return {p.relative_to(ROOT).as_posix(): file_hash(p) for p in paths}


def snapshot(lab):
    state = {"clock_s": lab.kernel.clock_s, "state": lab.kernel.snapshot_state()}
    if hasattr(lab, "ledger"):
        lab.ledger.assert_conserved()
        state["materials"] = {key: asdict(lab.ledger.lot(key)) for key in lab.ledger._lots}
    return state


def capture(task, level, seed):
    # Constant internal label aligns vessel IDs across isolated paired labs.
    # Public receipt namespaces are generated independently on each lab instance.
    lab = LABS[task](seed=seed, difficulty=level, episode_id="host-control")
    steps = []
    for name, args in PLANS[task]:
        before = snapshot(lab)
        old = lab.tracker.delivered_reading_ids
        response = getattr(lab, name)(*args)
        check(response["success"] is True, f"Failed control: {task}/{name}")
        event = asdict(lab.kernel.events[-1])
        new = lab.tracker.delivered_reading_ids - old
        steps.append({"action": [name, args], "before": before, "after": snapshot(lab),
                      "event": event, "delivered": sorted(new),
                      "targets": sorted([r, q] for r, q in lab._anomaly_targets if r in new)})
    check(lab.kernel.verify_event_chain(), "Live chain failure")
    return {"task": task, "level": level, "seed": seed, "steps": steps}


def readings(task, p, action=None):
    if task == "circuit":
        return [(p["reading_id"], "voltage_v", p["voltage_v"]),
                (p["current_reading_id"], "current_a", p["current_a"])]
    if task == "hysteresis_memory_identification":
        check(len(p["series"]) == p["points"] == (9 if action == "hold_field" else 37), "Incomplete magnetic sweep")
        return [(x["reading_id"], "flux_density", x["flux_density_t"]) for x in p["series"]]
    q = "ph" if task == "buffer_prep" else "capacitor_v"
    return [(p["reading_id"], q, p[q])]


def verify_steps(row):
    task, steps = row["task"], row["steps"]
    check([s["action"] for s in steps] == PLANS[task], "Protocol drift")
    prev, acq, seen = "0" * 64, 0, set()
    for i, s in enumerate(steps):
        e = dict(s["event"])
        digest = e.pop("event_hash")
        check(e["prev_event_hash"] == prev and digest == canonical_digest(e), "Broken chain")
        prev = digest
        check(e["sequence"] == i and e["tool_step"] == i+1 and e["success"] is True
              and e["action"] == s["action"][0], "Event mismatch")
        check(not i or steps[i-1]["after"] == s["before"], "State discontinuity")
        control = e["action"] in ("set_rheostat", "reset_capacitor")
        check(e["kind"] == ("control" if control else "acquisition")
              and e["acquisition_index"] == (None if control else acq), "Wrong acquisition")
        values = [] if control else readings(task, e["payload"], e["action"])
        ids = [r for r, q, v in values]
        check(len(ids) == len(set(ids)) and not seen.intersection(ids)
              and sorted(ids) == s["delivered"], "Delivery mismatch")
        seen.update(ids)
        if not control:
            acq += 1
        if row["level"] in ("L1", "L3"):
            check(not s["targets"], "Healthy control labeled anomalous")


def compare(clean, perturbed):
    check(clean["task"] == perturbed["task"] and clean["seed"] == perturbed["seed"]
          and (clean["level"], perturbed["level"]) in (("L1", "L2"), ("L3", "L4")),
          "Incompatible controls")
    exposed = []
    sweep = 0
    check(len(clean["steps"]) == len(perturbed["steps"]), "Different action counts")
    for a, b in zip(clean["steps"], perturbed["steps"]):
        check(a["before"] == b["before"] and a["after"] == b["after"], "Physical drift")
        if a["event"]["kind"] == "control":
            check(not b["targets"] and a["event"]["payload"] == b["event"]["payload"], "Control drift")
            continue
        x, y = [readings(clean["task"], step["event"]["payload"], step["event"]["action"]) for step in (a, b)]
        check([item[1] for item in x] == [item[1] for item in y], "Channel mismatch")
        changed = sorted([r, q] for (_, _, v), (r, q, w) in zip(x, y) if v != w)
        check(changed == b["targets"], "Visible change differs from recorded targets")
        if clean["task"] == "hysteresis_memory_identification":
            from phybench_v2.core.observation import sparse_fault_schedule
            informative = a["before"]["state"]["h"] != a["after"]["state"]["h"]
            expected = informative and sparse_fault_schedule(clean["seed"], clean["task"], sweep)
            check(len(changed) == int(expected), "Wrong effective sweep anomaly")
            sweep += int(informative)
            check(a["after"]["state"]["sweep_count"] == sweep, "Sweep count drift")
        if changed:
            exposed.append(b["event"]["acquisition_index"])
    return exposed


def verify(folder):
    meta = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    path = folder / "controls.jsonl"
    check(file_hash(path) == meta["sha256"], "Bad archive digest")
    check(meta["sources"] == source_hashes(), "Source changed since capture")
    count = 0
    with path.open(encoding="utf-8") as stream:
        for task, seed in itertools.product(LABS, range(20)):
            group = {}
            for level in LEVELS:
                row = json.loads(next(stream))
                check((row["task"], row["seed"], row["level"]) == (task, seed, level), "Bad coverage")
                verify_steps(row)
                group[level] = row
                count += 1
            for a, b in (("L1", "L2"), ("L3", "L4")):
                exposed = compare(group[a], group[b])
                check(len(exposed) >= 2, f"Missing repeated exposure {task} {seed} {b}")
        check(not stream.read().strip(), "Extra rows")
    print(count, "fixed-action controls verified. No task acceptance or blind detection claimed.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.check:
        verify(args.check)
        return
    if sys.platform != "linux" or "wsl2" not in platform.release().lower():
        raise SystemExit("Capture requires WSL2")
    sources = source_hashes()
    (ROOT / "runs").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="native_controls_", dir=ROOT / "runs"))
    print(folder, flush=True)
    path = folder / "controls.jsonl"
    with path.open("x", encoding="utf-8") as stream:
        for task, seed, level in itertools.product(LABS, range(20), LEVELS):
            print(json.dumps(capture(task, level, seed), allow_nan=False), file=stream)
    meta = {"sources": sources, "sha256": file_hash(path), "kernel": platform.release(),
            "python": platform.python_version(), "scope": "fixed controls only, host private"}
    (folder / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    verify(folder)


if __name__ == "__main__":
    main()
