"""Tests for v2 cross-process candidate isolation runner (no host truth, env, or private access)."""

from __future__ import annotations

import os
import sys
import platform
import tempfile
from pathlib import Path
from unittest.mock import patch
import unittest

from phybench_v2.core.candidate_runner import run_isolated_candidate
from phybench_v2.tasks.circuit import CircuitV2Lab


from phybench_v2.tasks.isolated import run_prototype
from phybench_v2.tasks.rc_circuit_fault import RCCircuitFaultV2Lab
from phybench_v2.tasks.buffer_prep import BufferPrepV2Lab
from phybench_v2.tasks.hysteresis_memory_identification import HysteresisV2Lab


@unittest.skipUnless(sys.platform == "linux" and "wsl2" in platform.release().lower(), "WSL2 required")
class TestV2CandidateIsolation(unittest.TestCase):
    def test_valid_public_candidate_runs_and_counts_calls(self) -> None:
        lab = CircuitV2Lab(seed=1, difficulty="L1")
        src = """
def solve(lab):
    lab.set_rheostat(5.0)
    r = lab.close_switch()
    lab.open_switch()
    return {"voltage_v": r["result"]["voltage_v"]}
"""
        out = run_isolated_candidate(
            src,
            tools={
                "set_rheostat": lab.set_rheostat,
                "close_switch": lab.close_switch,
                "open_switch": lab.open_switch,
            },
        )
        self.assertTrue(out["ok"])
        self.assertEqual(out["calls"], 3)
        self.assertEqual(out["rejected"], 0)
        self.assertEqual(out["execution_mode"], "v2-landlock-seccomp")
        self.assertTrue(lab.kernel.verify_event_chain())

    def test_candidate_cannot_access_private_attrs_or_host_env(self) -> None:
        with patch.dict(os.environ, {"PHYBENCH_SECRET_CANARY": "test-canary"}):
            lab = CircuitV2Lab(seed=2, difficulty="L3")
            src = """
import os
def solve(lab):
    leaked_env = os.environ.get("PHYBENCH_SECRET_CANARY")
    blocked = lab.physics_truth()["success"] is False
    return {"leaked_env": leaked_env, "private_blocked": blocked}
"""
            out = run_isolated_candidate(src, tools={"close_switch": lab.close_switch})
            self.assertTrue(out["ok"])
            self.assertIsNone(out["result"]["leaked_env"])
            self.assertTrue(out["result"]["private_blocked"])

    def test_budget_exceeded_enforced_in_runner(self) -> None:
        lab = CircuitV2Lab(seed=3, difficulty="L1")
        src = """
def solve(lab):
    last = None
    for _ in range(5):
        last = lab.close_switch()
    return last
"""
        out = run_isolated_candidate(src, tools={"close_switch": lab.close_switch}, max_calls=2)
        self.assertFalse(out["ok"])
        self.assertFalse(out["budget_compliant"])
        self.assertEqual(out["calls"], 3)
        self.assertEqual(out["rejected"], 1)
        self.assertEqual(lab.kernel.tool_step, 2)

    def test_os_boundary_precedes_import(self):
        with tempfile.TemporaryDirectory() as td:
            marker = Path(td) / "canary.txt"
            marker.write_text("test-only", encoding="utf8")
            src = f"""
import socket
def denied(fn):
    try:
        fn()
    except PermissionError:
        return True
    return False
def read_marker():
    with open({str(marker)!r}, "rb") as stream:
        stream.read()
before = denied(read_marker)
def solve(lab):
    return [before, denied(read_marker), denied(socket.socket)]
"""
            out = run_isolated_candidate(src, tools={})
            self.assertTrue(out["ok"])
            self.assertEqual(out["result"], [True, True, True])

    def test_four_public_interfaces_end_to_end(self):
        # Smoke only. A valid but scientifically wrong guess is a valid transport test.
        entries = [
            (CircuitV2Lab, "close_switch()", dict(emf_v=1, internal_resistance_ohm=1,
                                                 polarization_ohm_per_a=0)),
            (BufferPrepV2Lab, "prepare_beaker()", dict(beaker_id=0)),
            (RCCircuitFaultV2Lab, "wait_and_measure(1)", dict(r_ohm=22000, c_f=.0001, g_s=0, q_a_v2=0)),
            (HysteresisV2Lab, "ramp_field(1800, 1)", dict(up_fields=[200,400,600,800],
                down_fields=[-200,-400,-600,-800], component_t=.06, tau_s=0,
                response_family="rate_independent")),
        ]
        for cls, action, payload in entries:
            payload["observation_review"] = {"status":"consistent","readings":[]}
            with self.subTest(lab=cls.__name__):
                lab = cls(seed=0)
                source = f"""
def solve(lab):
    measured = lab.{action}
    if not measured["success"]:
        return None
    return lab.submit({payload!r})
"""
                out = run_prototype(lab, source)
                self.assertTrue(out["transport"]["ok"] and out["event_chain_valid"])
                self.assertEqual(out["transport"]["calls"], 2)
                self.assertEqual(out["transport"]["result"], {"success":True,"result":{"submitted":True}})
                self.assertTrue(out["host_grade"]["valid"])
                self.assertFalse(out["formal_task_eligible"])

    def test_timeout_during_candidate_silence(self):
        out = run_isolated_candidate("def solve(lab):\n    while True: pass", tools={}, timeout_s=3.)
        self.assertTrue(out["isolation_ready"])
        self.assertEqual(out["error"], "candidate timed out")

    def test_submit_is_frozen_and_never_returns_grading(self):
        lab = CircuitV2Lab(seed=4)
        out = run_prototype(lab, """
def solve(lab):
    bad = lab.submit({})
    answer = dict(emf_v=0, internal_resistance_ohm=0, polarization_ohm_per_a=0,
                  observation_review={"status":"consistent","readings":[]})
    first = lab.submit(answer)
    second = lab.submit(answer)
    return [bad["success"], first, second["success"]]
""")
        self.assertEqual(out["transport"]["result"], [False, {"success":True,"result":{"submitted":True}}, False])
        self.assertFalse(out["host_grade"]["passed"])
        self.assertEqual(lab.kernel.tool_step, 3)
        self.assertTrue(out["event_chain_valid"])


if __name__ == "__main__":
    unittest.main()
