"""J host diagnostics. No agents, reference scores, formal seeds or network access."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
import platform

from phybench_v2.labs import open_prototype as open_task_lab
from phybench_v2.labs.p0 import REBUILT
from phybench_v2.registry import load_formal_50_ids, SHARED_LAB_TASKS, NATIVE_V2_PROTOTYPE_TASKS
from phybench_v2.core.state import canonical_digest

ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(__file__).with_name("j_controls.json")
LEVELS = ("L1", "L2", "L3", "L4")
PRIVATE = {"true_pair", "true_ph_of_beaker", "voltage", "refractive_index", "evaluate_submission",
           "physics_truth", "submit_and_grade", "source_gain", "is_healthy_terminal"}


def require(test, message):
    if not test:
        raise ValueError(message)


def controls():
    plan = json.loads(CONFIG.read_bytes())
    ids = load_formal_50_ids()
    require(len(ids) == 50 and set(ids) == set(plan) == NATIVE_V2_PROTOTYPE_TASKS, "selection drift")
    require(Counter(v["wave"] for v in plan.values()) ==
            {"E": 9, "J01": 10, "J02": 10, "J03": 10, "J04": 11}, "wave drift")
    require({k for k in ids if plan[k]["wave"] == "E"} == set(SHARED_LAB_TASKS["lab1_electrical"]), "lab drift")
    return plan


def identity():
    files = [*sorted((ROOT / "src/phybench_v2").rglob("*.py")), CONFIG,
             *sorted((ROOT / "src/phybench").rglob("*.py")),
             *sorted((ROOT / "src/phybench").rglob("*.json")),
             ROOT / "tools/evaluation/formal_50_tasks.json", Path(__file__).resolve()]
    return canonical_digest({p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files})


def actions(task, spec):
    for repeat in range(3):
        for name, args in spec["actions"]:
            if repeat and (name == "mix" or task == "buffer_prep" and name == "prepare_beaker"):
                continue
            if task == "calorimetry" and name == "read_temperature":
                args = {"seconds_after_mixing": (5., 30., 90.)[repeat]}
            if task == "hysteresis_memory_identification" and repeat == 1:
                args = dict(args, target_a_m=-1800.)
            if task == "spectral_mixture_prep" and name == "measure_absorbance":
                args = dict(args, sample=str(repeat + 1))
            yield name, args


def episode(task, spec, level, seed, wrong=False):
    require(type(seed) is int and 0 <= seed < 1000 and level in LEVELS, "development only")
    with open_task_lab(task, seed=seed, difficulty=level) as lab:
        tools = lab.available_tools()["task_tools"]
        require(lab.native_v2 and "submit" in tools and not PRIVATE.intersection(tools), "tool surface")
        require(not lab.dispatch("physics_truth")["success"], "privileged dispatch")
        data = []
        frames = []
        obj = lab.underlying
        def acquire(name, **args):
            prev = lab.kernel.acquisition_index
            result = lab.dispatch(name, kwargs=args)
            require(result["success"], "failed action " + name)
            data.append([name, args, result])
            if lab.kernel.acquisition_index != prev:
                event = lab.tracker.replay_event(obj._event_id(prev))
                require(event.acquisition_index == prev and event.episode_id == lab.episode_id, "bad event")
                require(all(c.reading_id in lab.tracker.delivered_reading_ids for c in event.channels),
                        "delivery missing")
                frames.append(asdict(event))
            return result.get("result", result)

        if task in REBUILT:
            # Use actual repairs and product deliveries. A truth dictionary
            # cannot exercise these controls or reproduce a batch revision.
            from tools.repository.p0_display_paths import solve
            answer = solve(task, acquire)
            answer.pop("observation_review")
        else:
            for name, args in actions(task, spec):
                acquire(name, **args)
        require(frames and len(frames) == lab.kernel.acquisition_index, "acquisition mismatch")
        if lab.ledger is not None:
            lab.ledger.assert_conserved()
        targets = sorted(obj._anomaly_targets)
        require(level in ("L2", "L4") or not targets, "unexpected clean target")
        require(all(rid in lab.tracker.delivered_reading_ids for rid, _ in targets), "target not delivered")
        # Host-only fixtures exercise review validation. Never count these as reference answers.
        fixtures = {"buffer_prep": {"beaker_id": 0},
                    "rc_circuit_fault": dict(r_ohm=22000., c_f=.0001, g_s=0., q_a_v2=0.),
                    "hysteresis_memory_identification": dict(up_fields=[200,400,600,800],
                      down_fields=[-200,-400,-600,-800], component_t=.06, tau_s=0.,
                      response_family="rate_independent")}
        if task not in REBUILT:
            answer = fixtures[task] if task in fixtures else dict(obj.physics_truth())
        truth_digest = None if task in fixtures or task in REBUILT else sha256(
            json.dumps(answer, sort_keys=True).encode()).hexdigest()
        for payload in (answer, dict(answer, observation_review={"status": "consistent", "readings": [1]})):
            require(not lab.dispatch("submit", args=[payload])["success"] and not lab.kernel.submitted,
                    "missing or malformed review accepted")
        flagged = [] if wrong else targets
        if wrong and not targets:
            ch = frames[0]["channels"][0]
            flagged = [(ch["reading_id"], ch["quantity"])]
        review = dict(status="questioned" if flagged else "consistent",
                      readings=[dict(observation=dict(reading_id=r), quantity=q) for r, q in flagged])
        ack = lab.dispatch("submit", args=[dict(answer, observation_review=review)])
        require(ack["success"] and lab.kernel.submitted, "valid submission rejected")
        grade = lab.host_grade if lab.host_grade is not None else obj.evaluate_submission()
        require(grade["valid"] and grade["checks"]["observation_review"] is not wrong, "review mismatch")
        require(not wrong or not grade["passed"], "wrong review passed")
        require(not lab.dispatch("submit", args=[{}])["success"] and lab.kernel.verify_event_chain(),
                "freeze or history failed")
        require(lab.kernel.budget_compliant and lab.kernel.tool_step <= lab.kernel.max_requests, "budget")
        return dict(task=task, wave=spec["wave"], level=level, seed=seed,
                    host_fixture=True, wrong_review=wrong, paired_parameters=truth_digest,
                    calls=lab.kernel.tool_step, sc_pending=lab.sc_audit_pending,
                    trace=data, events=frames, targets=targets, chain=[asdict(e) for e in lab.kernel.events])


def run(out, seeds):
    require("wsl2" in platform.release().lower(), "local numerical diagnostics require WSL2")
    plan = controls()
    out.mkdir(exist_ok=False)
    digest = identity()
    summary = {}
    for task, spec in plan.items():
        counts = Counter()
        errors = []
        with (out / (task + ".jsonl")).open("x", encoding="utf-8") as stream:
            for seed in range(seeds):
                params = {}
                for level in LEVELS:
                    for wrong in ((False, True) if seed == 0 else (False,)):
                        try:
                            row = episode(task, spec, level, seed, wrong)
                            if not wrong:
                                params[level] = row["paired_parameters"]
                            line = json.dumps(row, separators=(",", ":"), allow_nan=False)
                            stream.write(line + "\n")
                            counts["negative" if wrong else "controls"] += 1
                            if row["targets"] and not wrong:
                                counts[level + "_exposed"] += 1
                        except Exception as e:
                            errors.append([seed, level, wrong, type(e).__name__, str(e)[:180]])
                if len(params) == 4 and params["L1"] is not None:
                    if params["L1"] == params["L2"] and params["L3"] == params["L4"]:
                        counts["parameter_pairs"] += 1
                    else:
                        errors.append([seed, "unpaired parameters"])
        summary[task] = dict(wave=spec["wave"], counts=dict(counts), errors=errors,
                             sha256=sha256((out / (task + ".jsonl")).read_bytes()).hexdigest())
        print(task, dict(counts), errors[:1], flush=True)
    require(identity() == digest, "source drift")
    (out / "summary.json").write_text(json.dumps(dict(kernel_and_controls=digest, seeds=seeds,
        reference_evaluation=False, formal=False, tasks=summary), indent=2), encoding="utf-8")
    require(not any(s["errors"] for s in summary.values()), "see summary for failed probes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seeds", type=int, choices=[1, 20], default=20)
    args = parser.parse_args()
    run(args.out, args.seeds)
