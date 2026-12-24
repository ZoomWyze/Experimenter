"""Validate a small anchor set and write a process-health baseline."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.evaluation.process_health import BASELINE_SCHEMA, SCHEMA_VERSION, probe_passes, summarize

REQUIRED_ANCHORS = {
    ("buffer_prep", "L1"),
    ("buffer_prep", "L3"),
    ("venturi_meter_fault_diagnosis", "L1"),
}


def build(paths: list[Path]) -> dict:
    if len(paths) not in (3, 4, 5):
        raise ValueError("Anchor probe must contain 3–5 episodes")
    rows = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    anchors = {(row.get("task"), row.get("difficulty")) for row in rows}
    if not REQUIRED_ANCHORS.issubset(anchors):
        raise ValueError("Anchor probe is missing a required task/difficulty stratum")
    passed, reasons = probe_passes(rows, required_count=3)
    if not passed:
        return {"schema": BASELINE_SCHEMA, "schema_version": SCHEMA_VERSION, "probe_passed": False,
                "created_at": datetime.now(timezone.utc).isoformat(), "reasons": reasons,
                "anchors": rows}
    process = summarize([row["process_metrics"] for row in rows])
    return {"schema": BASELINE_SCHEMA, "schema_version": SCHEMA_VERSION, "probe_passed": True,
            "created_at": datetime.now(timezone.utc).isoformat(), "reasons": [],
            "anchor_count": len(rows), "anchor_cells": [
                {"task": row["task"], "difficulty": row["difficulty"], "session_id": row.get("session_id")}
                for row in rows], **process}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode-summary", action="append", type=Path, required=True,
                        help="Probe attempt summary.json; repeat 3–5 times")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    baseline = build(args.episode_summary)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(baseline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"probe_passed": baseline["probe_passed"],
                      "reasons": baseline.get("reasons", []),
                      "anchor_count": baseline.get("anchor_count")}, ensure_ascii=False))
    return 0 if baseline["probe_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
