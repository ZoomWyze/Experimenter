"""WSL2 host runner for the fixed public-observation diagnostic. No formal scoring."""
from __future__ import annotations

import argparse
import itertools
import json
import math
import platform
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.repository.capture_native_controls import LABS, LEVELS, check, file_hash, source_hashes
from tools.repository import v2_public_analysis as policy


def sources():
    files = [Path(__file__).resolve(), Path(policy.__file__).resolve()]
    return {**source_hashes(), **{p.relative_to(ROOT).as_posix(): file_hash(p) for p in files}}


def policy_input(lab, task):
    records = []
    for name, args in policy.plan(task):
        receipt = getattr(lab, name)(*args)
        check(receipt["success"] is True, f"Action failed: {name}")
        records.append({"action": [name, args], "result": receipt["result"]})
    check(lab.kernel.tool_step == len(records) <= 199 and lab.kernel.verify_event_chain(), "Trace")
    return json.loads(json.dumps(records, allow_nan=False))


def capture(task, seed, level):
    lab = LABS[task](seed=seed, difficulty=level)
    visible = policy_input(lab, task)
    prediction = policy.analyze(task, visible)
    # Host labels are accessed only after a public-data prediction has been made.
    return {"task": task, "seed": seed, "level": level, "public": visible, "prediction": prediction,
            "host_targets": sorted([r, q] for r, q in lab._anomaly_targets)}


def verify_row(row):
    task = row["task"]
    result = row["prediction"]
    flags, train, hold = policy.observations(task, row["public"])
    check(flags == result["flagged"] and train == result["train"] and hold == result["held_out"],
          "Public observation mismatch")
    for name in ("base", "extended"):
        fit = result["models"][name]
        model, (initial, _, _), n = policy.predictor(task, name == "extended")
        check(len(fit["params"]) == (n if name == "base" else len(initial)), "Parameter count")
        predicted = [model(x, *fit["params"]) for x in policy.AXES[task][1]]
        check(len(predicted) == len(fit["prediction"]) == len(hold)
              and all(math.isclose(a, b, abs_tol=1e-10) for a, b in zip(predicted, fit["prediction"])),
              "Prediction mismatch")
        rms = math.sqrt(sum((x-y)**2 for x, y in zip(predicted, hold))/len(hold))
        check(math.isclose(rms, fit["rms"], abs_tol=1e-10), "Residual mismatch")
    truth = set(map(tuple, row["host_targets"]))
    observed = set(map(tuple, flags))
    check(len(truth) == len(row["host_targets"]), "Duplicate host target")
    if row["level"] in ("L1", "L3"):
        check(not truth, "Unexpected healthy label")
    return truth, observed


def verify_pair(clean, test):
    """Reconstruct exposure from visibly changed readouts, independently of host labels."""
    task = test["task"]
    check(clean["task"] == task and clean["seed"] == test["seed"]
          and (clean["level"], test["level"]) in (("L1", "L2"), ("L3", "L4")), "Bad pairing")
    check(len(clean["public"]) == len(test["public"]), "Mismatched trace lengths")
    changed = set()
    for left, right in zip(clean["public"], test["public"]):
        check(left["action"] == right["action"], "Mismatched controls")
        a, b = left["result"], right["result"]
        action = left["action"][0]
        if task == policy.HYST:
            points = 9 if action == "hold_field" else 37
            check(len(a["series"]) == len(b["series"]) == points, "Incomplete segment")
            for j, (x, y) in enumerate(zip(a["series"], b["series"])):
                check(x["point"] == y["point"] == j and x["field_a_m"] == y["field_a_m"],
                      "Field drift")
                if x["flux_density_t"] != y["flux_density_t"]:
                    changed.add((y["reading_id"], "flux_density"))
        elif action in ("set_rheostat", "reset_capacitor"):
            check(a == b, "Control drift")
        else:
            q = {policy.CIRCUIT: "voltage_v", policy.RC: "capacitor_v", policy.BUFFER: "ph"}[task]
            for key in a:
                if key not in (q, "reading_id", "event_id", "current_reading_id"):
                    check(a[key] == b[key], "Non-target drift")
            if a[q] != b[q]:
                changed.add((b["reading_id"], q))
    check(changed == set(map(tuple, test["host_targets"])), "Labels differ from displayed changes")


def summarize(path, seeds):
    table = {}
    profiles = {}
    with path.open(encoding="utf-8") as stream:
        for task, seed, level in itertools.product(LABS, seeds, LEVELS):
            row = json.loads(next(stream))
            check((row["task"], row["seed"], row["level"]) == (task, seed, level), "Coverage")
            truth, flags = verify_row(row)
            if level in ("L1", "L3"):
                control = row
            else:
                verify_pair(control, row)
            counts = table.setdefault(task, {}).setdefault(level, {
                "episodes": 0, "exposed_episodes": 0, "unexposed_episodes": 0, "targets": 0,
                "exact_among_exposed": 0, "fp_episodes": 0, "false_positives": 0, "missed": 0,
                "extended_lower_error": 0})
            curve = tuple(row["prediction"]["train"] + row["prediction"]["held_out"])
            unique = profiles.setdefault((task, level), set())
            unique.add(curve)
            counts["distinct_display_profiles"] = len(unique)
            counts["episodes"] += 1
            counts["exposed_episodes" if truth else "unexposed_episodes"] += 1
            counts["targets"] += len(truth)
            counts["exact_among_exposed"] += int(bool(truth) and flags == truth)
            counts["fp_episodes"] += int(bool(flags-truth))
            counts["false_positives"] += len(flags-truth)
            counts["missed"] += len(truth-flags)
            fits = row["prediction"]["models"]
            counts["extended_lower_error"] += int(fits["extended"]["rms"] < fits["base"]["rms"])
        check(not stream.read().strip(), "Extra rows")
    return table


def verify(folder):
    meta = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    path = folder / "per_seed_predictions.jsonl"
    check(meta["sources"] == sources() and meta["sha256"] == file_hash(path), "Archive/source drift")
    seeds = meta["seeds"]
    check(len(seeds) == 20 and all(type(n) is int and n >= 0 for n in seeds)
          and seeds == list(range(seeds[0], seeds[0]+20)), "Seed coverage")
    check(meta["summaries"] == summarize(path, meta["seeds"]), "Summary mismatch")
    print("320 public-data diagnostic records checked, not task acceptance.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", type=Path)
    parser.add_argument("--seed-start", type=int, default=0)
    args = parser.parse_args()
    if args.check:
        verify(args.check)
        return
    if sys.platform != "linux" or "wsl2" not in platform.release().lower():
        raise SystemExit("Capture requires WSL2")
    if args.seed_start < 0:
        parser.error("seed-start must be nonnegative")
    import scipy
    start = sources()
    seeds = list(range(args.seed_start, args.seed_start + 20))
    (ROOT / "runs").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="v2_public_science_", dir=ROOT / "runs"))
    print(folder, flush=True)
    path = folder / "per_seed_predictions.jsonl"
    with path.open("x", encoding="utf-8") as stream:
        for task, seed, level in itertools.product(LABS, seeds, LEVELS):
            print(json.dumps(capture(task, seed, level), allow_nan=False), file=stream)
    meta = {"seeds": seeds, "sources": start, "sha256": file_hash(path), "python": platform.python_version(),
            "kernel": platform.release(), "scipy": scipy.__version__, "summaries": summarize(path, seeds),
            "scope": "Host-only labels, public-input diagnostic. No formal scoring or isolated candidate."}
    (folder / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    verify(folder)


if __name__ == "__main__":
    main()
