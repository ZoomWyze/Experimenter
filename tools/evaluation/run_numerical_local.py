"""Run an external numerical candidate on Linux/WSL, without Docker or Isaac."""
from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    parser.add_argument("--candidate", type=Path, required=True,
                        help="Single Python file defining solve(lab); never a reference fallback")
    parser.add_argument("--difficulty", choices=("L1", "L2", "L3", "L4"), default="L1")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--output", type=Path, help="New output directory under this project's runs/")
    args = parser.parse_args(argv)
    if sys.platform != "linux" or platform.machine() != "x86_64":
        parser.error("Use Linux x86_64 or WSL2; native Windows is not supported")
    if sys.version_info < (3, 10):
        parser.error("Python >= 3.10 is required")

    from phybench.robot_free.plugins import get_robot_free_plugin
    from phybench.robot_free.runner import run_episode
    from phybench.core.execution import atomic_json

    get_robot_free_plugin(args.task)  # Validate before creating output files.
    candidate = args.candidate.resolve(strict=True)
    if not candidate.is_file():
        parser.error("Candidate must be a file")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = (args.output or ROOT / "runs" / ("local-" + args.task + "-" + stamp)).resolve()
    runs = (ROOT / "runs").resolve()
    if output == runs or not output.is_relative_to(runs):
        parser.error("Output must be a new directory inside this project's runs/")
    # Do not overwrite an earlier episode, including failed runs.
    output.mkdir(parents=True, exist_ok=False)
    # Freeze the exact submitted bytes, even if the original file is later edited.
    submitted = output / "candidate.py"
    source = candidate.read_bytes()
    submitted.write_bytes(source)
    config = {"task": args.task, "difficulty": args.difficulty, "seed": args.seed,
              "execution_mode": "isolated-candidate", "candidate_sha256": hashlib.sha256(source).hexdigest(),
              "platform": platform.platform(), "kernel": platform.release(),
              "python": platform.python_version(), "started_at": stamp}
    atomic_json(output / "local-config.json", config)
    (output / "config.env").write_text(
        f"task={args.task}\ndifficulty={args.difficulty}\nseed={args.seed}\n"
        "track=robot-free-coding\nexecution_mode=isolated-candidate\n", encoding="utf-8")
    print(f"Running isolated candidate; output: {output}", flush=True)
    with (output / "stdout.log").open("w", encoding="utf-8") as log:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            result = run_episode(task_id=args.task, seed=args.seed, difficulty=args.difficulty,
                                 output_dir=output, candidate_path=str(submitted))
    print(json.dumps({key: result.get(key) for key in
                      ("status", "valid", "passed", "score", "execution_mode", "candidate_error")},
                     ensure_ascii=False))
    print(f"Results saved to {output}")
    return 0 if result.get("passed") else 2


if __name__ == "__main__":
    raise SystemExit(main())
