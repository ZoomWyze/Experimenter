#!/usr/bin/env python3
"""Check that a AI4S-Experimenter checkout is safe to publish as source code."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path


FORBIDDEN_PREFIXES = (
    ".env",
    ".runtime/",
    ".secrets/",
    "archive/",
    "data/raw/",
    "runs/",
)
ALLOWED_EXACT = {".env.example", "runs/README.md"}
# Curated demo videos (tools/tasks/record_demo.py); run recordings stay out of the repository.
ALLOWED_VIDEO_PREFIX = "videos/l1/"
FORBIDDEN_SUFFIXES = (".avi", ".log", ".mp4", ".pyc", ".zip")
MAX_TRACKED_BYTES = 25 * 1024 * 1024


def git_lines(root: Path, *arguments: str) -> list[str]:
    output = subprocess.check_output(
        ["git", *arguments], cwd=root, text=True, stderr=subprocess.STDOUT
    )
    return [line for line in output.splitlines() if line]


def forbidden(path: str) -> bool:
    if path in ALLOWED_EXACT:
        return False
    # Mirrors .gitignore's `!videos/l1/*.mp4`: one level, no subdirectories.
    if path.startswith(ALLOWED_VIDEO_PREFIX) and path.endswith(".mp4") and "/" not in path[len(ALLOWED_VIDEO_PREFIX):]:
        return False
    if path == ".env" or any(path.startswith(prefix) for prefix in FORBIDDEN_PREFIXES):
        return True
    parts = Path(path).parts
    return "__pycache__" in parts or path.endswith(FORBIDDEN_SUFFIXES)


def check(root: Path) -> list[str]:
    errors: list[str] = []
    tracked = git_lines(root, "ls-files")
    candidates = set(tracked)
    candidates.update(git_lines(root, "ls-files", "--others", "--exclude-standard"))

    for path in sorted(candidates):
        if forbidden(path):
            errors.append(f"publish-unsafe path is not ignored: {path}")

    for path in tracked:
        source = root / path
        if source.is_file() and source.stat().st_size > MAX_TRACKED_BYTES:
            errors.append(
                f"tracked file exceeds 25 MiB: {path} ({source.stat().st_size} bytes)"
            )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    errors = check(root)
    if errors:
        print("repository check failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    tracked = len(git_lines(root, "ls-files"))
    print(f"repository check passed: {tracked} tracked files; publish boundary is clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
