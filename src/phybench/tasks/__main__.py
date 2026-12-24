"""Inspect and validate registered AI4S-Experimenter tasks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import BUILTIN_TASKS, get_task


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m phybench.tasks")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("list", help="list registered tasks")
    show = subparsers.add_parser("show", help="show one task contract")
    show.add_argument("task")
    show.add_argument("--json", action="store_true")
    check = subparsers.add_parser("check", help="validate task paths in a repository")
    check.add_argument("task", nargs="?", default="all")
    check.add_argument("--root", type=Path, default=Path.cwd())
    return parser


def main() -> int:
    args = _parser().parse_args()
    if args.command == "list":
        for task in BUILTIN_TASKS.values():
            print(f"{task.id}\t{task.title}\t{','.join(track.id for track in task.tracks)}")
        return 0
    if args.command == "show":
        task = get_task(args.task)
        if args.json:
            print(json.dumps(task.to_dict(), indent=2, ensure_ascii=False))
        else:
            print(f"{task.id}: {task.title}")
            print(task.summary)
            print(f"stage: {task.stage_path}")
            for track in task.tracks:
                print(f"- {track.id}: {track.runner} ({'rendered' if track.rendered else 'headless'})")
        return 0

    tasks = BUILTIN_TASKS.values() if args.task == "all" else (get_task(args.task),)
    failed = False
    for task in tasks:
        missing = task.validate_layout(args.root)
        if missing:
            failed = True
            print(f"{task.id}: missing")
            for path in missing:
                print(f"  - {path}")
        else:
            print(f"{task.id}: ok")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
