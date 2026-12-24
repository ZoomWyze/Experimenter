"""Inspect task-owned robot-free plugins."""

from __future__ import annotations

import argparse
import importlib.util

from .plugins import ROBOT_FREE_PLUGINS


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m phybench.robot_free")
    parser.add_argument("command", choices=("list",))
    parser.add_argument("--capability", choices=("numeric", "replay"), default="numeric")
    args = parser.parse_args()
    if args.command == "list":
        for task_id in ROBOT_FREE_PLUGINS:
            if args.capability == "replay" and importlib.util.find_spec(f"phybench.tasks.{task_id}.isaac_replay") is None:
                continue
            print(task_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
