"""Offline verification of the original WSL2 transport batch and captured test logs."""
from __future__ import annotations

import ast
import hashlib
import itertools
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs"
SNAP = RUNS / "isolation_pre_audit_sources"
LOGS = RUNS / "v2_isolation_integration"
BATCH = RUNS / "v2_isolated_4x4_xfmjz5p7"
CALLS = {"circuit":3, "buffer_prep":4, "rc_circuit_fault":3, "hysteresis_memory_identification":2}


def require(value, msg):
    if not value:
        raise ValueError(msg)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    manifest = BATCH / "manifest.json"
    require(digest(manifest) == "bc6b77aa667fe30fcb6821215cabac4a96b41efea93c9f0d22a3abaffda8c92c", "Manifest")
    m = json.loads(manifest.read_text(encoding="utf-8"))
    records = BATCH / "integration.jsonl"
    require(digest(records) == m["sha256"], "Transport log")
    require(digest(SNAP / "tools/repository/run_v2_isolated_4x4.py") == m["script_sha256"], "Source")
    rows = [json.loads(line) for line in records.read_text(encoding="utf-8").splitlines()]
    require(len(rows) == m["total"] == 16 and {(r["task_id"], r["difficulty"], r["seed"]) for r in rows}
            == set(itertools.product(CALLS, ("L1", "L2", "L3", "L4"), (7,))), "Coverage")
    for r in rows:
        require(r["calls"] == CALLS[r["task_id"]] and r["rejected"] == 0 and
                r["execution_mode"] == "v2-landlock-seccomp" and r["transport_ok"] is True and
                r["event_chain_valid"] is True and r["host_grade_present"] is False and
                r["formal_task_eligible"] is False and r["error"] is None, "Legacy transport")
    print("16 transport rows, 48 calls, 0 host grades. No raw event payloads in this batch.")
    expected = set()
    for f in (SNAP / "tests/v2").glob("test*.py"):
        for cls in ast.parse(f.read_text(encoding="utf-8-sig")).body:
            if isinstance(cls, ast.ClassDef):
                expected.update((f.stem,cls.name,n.name) for n in cls.body
                                if isinstance(n,ast.FunctionDef) and n.name.startswith("test_"))
    require(len(expected) == 78, "Archived test inventory")
    for version, checksum, skips in [
        ("310", "912cd7a89a0c0be21da470a5e7275731f06e5e15348c96c50b543eafbb339b0d", set()),
        ("312", "9ec2038689ec2a06673910df537101ef4a3c5e44d4046de5a36843f06a9eb12f",
         {"test_fit_does_not_use_held_out_observations"})]:
        f = LOGS / f"py{version}_full.log"
        require(digest(f) == checksum, "Test log changed")
        log = f.read_text(encoding="utf-8")
        found = re.findall(r"^(test_\w+) \((test_\w+)\.(\w+)(?:\.\1)?\) \.\.\. (ok|skipped)", log, re.M)
        require(len(found) == 78 and {(m,c,n) for n,m,c,v in found} == expected and
                {n for n,m,c,v in found if v=="skipped"} == skips, "Test results")
        print(f.name, len(found)-len(skips), "passed,", len(skips), "skipped")


if __name__ == "__main__":
    verify()
