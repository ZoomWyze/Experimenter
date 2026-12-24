"""Verify and deterministically replay a saved numerical run without an API call."""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from phybench.core.run_manifest import public_contract_sha256, verify_run_artifacts


SEMANTIC_FIELDS = ("valid", "passed", "score", "status", "failed_gates", "outcome")


def replay(run_dir: str | Path, *, verify_only: bool = False) -> dict:
    root = Path(run_dir)
    manifest, events = verify_run_artifacts(root)
    task_id = manifest["task"]
    if public_contract_sha256(task_id) != manifest["contract_sha256"]:
        raise ValueError("Current public task contract differs from the recorded run")
    if manifest["track"] == "studio-visual":
        if not verify_only:
            raise ValueError("Visual runs can be replayed only in the approved visual-track runtime")
        return {"verified": True, "replayed": False, "reason": "visual event chain verified offline"}
    if verify_only:
        return {"verified": True, "replayed": False, "reason": "event chain verified offline"}

    from phybench.core.evaluator_freeze import evaluator_identity
    from phybench.robot_free.isolation import public_tools
    from phybench.robot_free.plugins import get_robot_free_plugin

    frozen_path = root / "evaluator-freeze.json"
    expected_evaluator = manifest.get("evaluator_sha256")
    if frozen_path.exists():
        frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
        expected_evaluator = expected_evaluator or frozen.get("sha256")
    plugin = get_robot_free_plugin(task_id)
    result_path = root / "result.json"
    if result_path.exists():
        recorded = json.loads(result_path.read_text(encoding="utf-8"))
    else:
        full = json.loads((root / "full_result.json").read_text(encoding="utf-8"))
        recorded = full.get("result", {})
    with tempfile.TemporaryDirectory(prefix="phybench-replay-") as temporary:
        lab = plugin.create_lab(seed=int(manifest["seed"]), output_dir=temporary,
                                difficulty=manifest.get("difficulty"))
        current_identity = evaluator_identity(task_id, lab)
        if expected_evaluator and current_identity["sha256"] != expected_evaluator:
            raise ValueError("Current evaluator differs from the recorded run")
        tools = public_tools(lab)
        call_count = 0
        submit_seen = False
        for event in events:
            payload = event.get("payload", {})
            if event.get("type") != "tool_call":
                continue
            name = payload.get("name")
            arguments = payload.get("arguments", {})
            if not isinstance(name, str) or not isinstance(arguments, dict):
                raise ValueError(f"Malformed tool call at event {event['sequence']}")
            # These artifacts are produced after broker-side validation. Invoke
            # only recorded public tool names so privileged reference adapters
            # can replay their stored submission representation as recorded.
            reply = tools[name](**arguments)
            if name == "submit":
                submit_seen = True
                if isinstance(reply, dict) and reply.get("success") is False:
                    raise ValueError(f"Recorded submission was rejected at event {event['sequence']}")
            call_count += 1
        replay_answer = lab.submitted_answer
        if replay_answer is None and not submit_seen:
            replay_answer = recorded.get("candidate_answer")
        observed = plugin.evaluate_episode(lab, replay_answer)
    mismatched = [field for field in SEMANTIC_FIELDS if recorded.get(field) != observed.get(field)]
    if mismatched:
        raise ValueError("Replayed scientific result differs in " + ", ".join(mismatched))
    return {"verified": True, "replayed": True, "task": task_id,
            "seed": manifest["seed"], "tool_calls": call_count,
            "passed": observed.get("passed"), "status": observed.get("status")}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", nargs="?", type=Path)
    parser.add_argument("--run-id", help="resolve one run directory under --runs-root")
    parser.add_argument("--runs-root", type=Path, default=Path("runs"))
    parser.add_argument("--verify-only", action="store_true",
                        help="check hashes without recreating the scientific episode")
    args = parser.parse_args(argv)
    if args.run_id:
        if Path(args.run_id).name != args.run_id or args.run_dir:
            parser.error("--run-id must be a single directory name and cannot be combined with run_dir")
        run_dir = args.runs_root / args.run_id
    elif args.run_dir:
        run_dir = args.run_dir
    else:
        parser.error("provide run_dir or --run-id")
    print(json.dumps(replay(run_dir, verify_only=args.verify_only), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
