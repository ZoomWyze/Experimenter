"""Generic runner for direct-intervention scientific task plugins."""

from __future__ import annotations

import inspect
import json
import os
import traceback
from pathlib import Path

from phybench.robot_free.isolation import IsolationUnavailable, run_candidate
from phybench.robot_free.plugins import get_robot_free_plugin
from phybench.core.execution import EXECUTION_PROTOCOL, MAX_TOOL_REQUESTS, atomic_json, missing_artifacts
from phybench.core.provenance import capture_provenance
from phybench.core.evaluator_freeze import FrozenEvaluator, preflight, normalize


def _write_json(path: Path, value) -> None:
    atomic_json(path, value)


def _write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, allow_nan=False) + "\n" for row in rows))


def run_episode(
    *,
    task_id: str,
    seed: int,
    output_dir: Path,
    candidate_path: str = "",
    difficulty: str | None = None,
) -> dict:
    plugin = get_robot_free_plugin(task_id)
    preflight(output_dir)
    factory_kwargs = {"seed": seed, "output_dir": output_dir}
    if difficulty:
        parameters = inspect.signature(plugin.create_lab).parameters
        forwards_keywords = any(parameter.kind == inspect.Parameter.VAR_KEYWORD
                                for parameter in parameters.values())
        if "difficulty" not in parameters and not forwards_keywords:
            raise ValueError(f"task {task_id!r} does not define difficulty levels")
        factory_kwargs["difficulty"] = difficulty
    lab = plugin.create_lab(**factory_kwargs)
    frozen_evaluator = FrozenEvaluator(task_id, lab, output_dir)
    provenance = capture_provenance()
    candidate_error = None
    candidate_return = None
    isolation_error = False
    try:
        if candidate_path:
            candidate_return = run_candidate(lab, candidate_path)
        else:
            # This bundled, trusted development oracle may use explicitly
            # privileged display records. It is never a candidate-code path.
            candidate_return = plugin.reference_solve(lab)
    except IsolationUnavailable as exc:
        candidate_error = str(exc)
        isolation_error = True
    except BaseException as exc:
        candidate_error = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()

    answer = lab.submitted_answer
    from phybench.core.discovery_contract import enabled as discovery_enabled
    # New public contracts require a broker-accepted, frozen submission. A
    # candidate return value must not enter a developer native compatibility path.
    if answer is None and isinstance(candidate_return, dict) and not (candidate_path and discovery_enabled(task_id)):
        answer = candidate_return
    result = plugin.evaluate_episode(lab, answer)
    result = frozen_evaluator.attach(result)
    result.update(
        {
            "task": task_id,
            "track": "robot-free-coding",
            "seed": int(seed),
            "candidate": candidate_path or f"phybench.tasks.{task_id}.robot_free.reference_solve",
            "candidate_error": candidate_error,
            "robot_present": False,
            "direct_interventions": True,
            "execution_mode": "isolated-candidate" if candidate_path else "trusted-reference",
            "execution_protocol": EXECUTION_PROTOCOL,
            "max_tool_requests": MAX_TOOL_REQUESTS,
            "automatic_retries": 0,
            "provenance": provenance,
        }
    )
    if candidate_error:
        result["passed"] = False
        if result.get("status") == "passed":
            result.update(status="failed", reason="Candidate execution failed")
    if isolation_error:
        result.update(valid=False, status="infra_error", reason="Candidate isolation unavailable")

    result = frozen_evaluator.attach(result)
    episode = lab.export_episode()
    episode["result"] = result
    episode["candidate_error"] = candidate_error
    _write_json(output_dir / "result.json", result)
    _write_json(output_dir / "full_result.json", episode)
    _write_jsonl(output_dir / "transcript.jsonl", lab.transcript)
    from phybench.robot_free.dashboard import build_dashboard
    build_dashboard(output_dir)
    from phybench.tasks import get_task
    missing = missing_artifacts(output_dir, get_task(task_id).track("cli").required_artifacts)
    if missing:
        result.update(valid=False, passed=False, status="infra_error", reason="Missing episode artifacts")
        episode["result"] = result
        _write_json(output_dir / "full_result.json", episode)
        _write_json(output_dir / "result.json", result)
        build_dashboard(output_dir)
    from phybench.core.run_manifest import write_run_artifacts
    write_run_artifacts(output_dir, task_id=task_id, seed=seed, difficulty=lab.difficulty,
                        track="robot-free-coding", result=result, events=lab.transcript)
    print("ROBOT_FREE_RESULT=" + json.dumps(result, sort_keys=True), flush=True)
    return result


def main() -> int:
    task_id = os.environ["PHYBENCH_ROBOT_FREE_TASK"]
    seed = int(os.environ.get("PHYBENCH_SEED", "0"))
    output_dir = Path(os.environ.get("PHYBENCH_OUTPUT_DIR", "/outputs"))
    candidate_path = os.environ.get("PHYBENCH_CANDIDATE", "")
    difficulty = os.environ.get("PHYBENCH_DIFFICULTY", "").strip() or None
    result = run_episode(
        task_id=task_id,
        seed=seed,
        output_dir=output_dir,
        candidate_path=candidate_path,
        difficulty=difficulty,
    )
    return 0 if result.get("passed") else 2


if __name__ == "__main__":
    raise SystemExit(main())
