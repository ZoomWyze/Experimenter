"""Private WSL2 development replays through default P0. Never an agent evaluation."""
from __future__ import annotations

import argparse
import copy
import functools
import json
from pathlib import Path
import platform
from unittest.mock import patch
import traceback

from phybench_v2 import KERNEL_VERSION
from phybench_v2.labs import open_task_lab
from phybench_v2.labs.p0 import DIRECT, REBUILT
from phybench_v2.labs.tool_naming import dealias_tool_name
from phybench_v2.registry import load_formal_50_ids

SPECIAL = set(REBUILT) | set(DIRECT)
LEVELS = ("L1", "L2", "L3", "L4")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def registered(task, original):
    """Record top-level registered operations on a separate bench, then replay on fresh P0."""
    from phybench.robot_free import isolation
    from phybench.robot_free.plugins import get_robot_free_plugin
    from phybench.robot_free.isolation import public_tools

    plugin = get_robot_free_plugin(task)
    calls = []
    payloads = []
    dispatch = isolation.dispatch

    def observe_submit(tools, request):
        if request.get("name") == "submit":
            payloads.append(copy.deepcopy(request["kwargs"]))
        return dispatch(tools, request)

    # Clone before the first action so episode-scoped public reading IDs match.
    with patch.object(isolation, "dispatch", observe_submit):
        lab = copy.deepcopy(original)
        busy = False

        def watch(name, fn):
            @functools.wraps(fn)
            def wrapper(*args, **kwargs):
                nonlocal busy
                if busy:
                    return fn(*args, **kwargs)
                busy = True
                try:
                    value = fn(*args, **kwargs)
                    calls.append((name, copy.deepcopy(args), copy.deepcopy(kwargs)))
                    return value
                finally:
                    busy = False
            return wrapper

        for name, method in public_tools(lab).items():
            if name not in ("submit", "help", "state_hypothesis"):
                setattr(lab, name, watch(name, method))
        if task == "friction":
            lab.check_motion = watch("read_static_motion", lab.check_motion)
        plugin.reference_solve(lab)
        payload, = payloads
        payload.pop("decision_summary", None)
        require(lab.submitted_answer is not None, "reference not submitted")
        # Match the public JSON transport (also converts NumPy float64 values).
        return json.loads(json.dumps([calls, payload], allow_nan=False))


def run(task, seed, level, row):
    with open_task_lab(task, seed=seed, difficulty=level) as ep:
        row.update(steps=[], kind="registered_replay")
        tools = ep.candidate_tools()

        def action(name, args, kw):
            public = dealias_tool_name(name)
            r = tools[public](*args, **kw)
            row["steps"].append([public, args, kw, r])
            require(r.get("success"), "action rejected: " + name)
            return r["result"]
        if task in SPECIAL:
            from tools.repository.p0_display_paths import solve
            row["kind"] = "display_control"
            payload = solve(task, lambda name, **kw: action(name, [], kw))
        else:
            calls, payload = registered(task, ep.underlying._bench)
            require(calls and "observation_review" in payload, "empty reference")
            row["planned"] = len(calls) + 1
            for name, args, kw in calls:
                action(name, args, kw)
        row["answer"] = payload
        # A separate copy of the exact pre-submission state gets a missed-anomaly
        # control. Its grading, budget and ledger cannot change the primary run.
        if payload["observation_review"]["status"] == "questioned":
            memo = {id(ep._temp_dir): None} if ep._temp_dir is not None else {}
            plugin = getattr(ep.underlying, "_plugin", None)
            if plugin is not None:
                # Imported module is immutable code, not part of mutable episode state.
                memo[id(plugin)] = plugin
            clone = copy.deepcopy(ep, memo)
            missed = dict(payload, observation_review={"status": "consistent", "readings": []})
            accepted = clone.candidate_tools()["submit"](missed)
            row["missed_review_rejected"] = (accepted.get("success") is True
                                             and clone.kernel.submitted
                                             and clone.host_grade["valid"] is True
                                             and clone.host_grade["passed"] is False)
        ack = tools["submit"](payload)
        require(ack.get("success") and ep.kernel.submitted, "submit rejected")
        require(ack["result"] == {"submitted": True}, "non-acknowledgement")
        grade = ep.host_grade
        if task in SPECIAL:
            row["failed_components"] = [k for k,v in grade.get("checks", {}).items() if not v]
        row.update(valid=grade["valid"], passed=grade["passed"], requests=ep.kernel.tool_step,
                   acquisitions=ep.kernel.acquisition_index)
        require(ep.kernel.verify_event_chain() and ep.kernel.budget_compliant
                and row["requests"] == len(row["steps"])+1 and row["acquisitions"] > 0, "chain or budget")
        require(not tools["submit"](payload).get("success"), "not frozen")
        require(row["valid"] and row["passed"], "scientific failure")
        require(row.get("missed_review_rejected", True), "missed review accepted")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--tasks", nargs="+")
    parser.add_argument("--levels", nargs="+", choices=LEVELS, default=LEVELS)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    require("wsl2" in platform.release().lower() and 0 <= args.seed < 1000, "WSL2 development only")
    tasks = load_formal_50_ids()
    selected = args.tasks or list(tasks)
    require(len(set(selected)) == len(selected) and set(selected) <= set(tasks), "selection")
    args.output.mkdir(exist_ok=False)
    summary = []
    for task in selected:
        for level in args.levels:
            row = dict(task=task, level=level, seed=args.seed, kernel=KERNEL_VERSION,
                       track="cli", formal=False, agent=False, ok=False)
            try:
                run(task, args.seed, level, row)
                row["ok"] = True
            except Exception as exc:
                row["issue"] = str(exc)[:160]
                row["traceback"] = traceback.format_exc()
            path = args.output / f"{task}-{level}.json"
            path.write_text(json.dumps(row, default=str, allow_nan=False), encoding="utf-8")
            summary.append({k: v for k, v in row.items() if k not in ("steps","answer","traceback")})
            print(task, level, row["ok"], len(row.get("steps", [])), flush=True)
    (args.output/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return int(any(not row["ok"] for row in summary))


if __name__ == "__main__":
    raise SystemExit(main())
