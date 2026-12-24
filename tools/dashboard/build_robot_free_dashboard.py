#!/usr/bin/env python3
"""Compatibility entry point for the packaged numerical dashboard builder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from phybench.robot_free.dashboard import main

if __name__ == "__main__":
    raise SystemExit(main())
