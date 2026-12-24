"""All formal tasks use their task-owned V2 implementation by default."""

from __future__ import annotations

import subprocess
import sys
import unittest

from phybench_v2.labs import open_task_lab
from phybench_v2.registry import BLOCKED_SC_TASKS, load_formal_50_ids


class NativeV2DefaultRoutes(unittest.TestCase):
    def test_every_formal_task_routes_to_native_v2(self):
        for task_id in load_formal_50_ids():
            for level in ("L1", "L2", "L3", "L4"):
                with self.subTest(task=task_id, level=level), open_task_lab(
                    task_id, seed=17, difficulty=level
                ) as lab:
                    self.assertTrue(type(lab.underlying).__module__.startswith("phybench_v2.tasks"))
                    self.assertTrue(lab.dispatch("help")["success"])
                    self.assertTrue(lab.dispatch(
                        "lab_op_calculate",
                        kwargs={"program": {"outputs": {"value": "sqrt(9)"}}},
                    )["success"])
                    self.assertFalse(lab.sc_audit_pending)
                    self.assertTrue(lab.g01_human_signed)

    def test_routes_open_without_legacy_package(self):
        source = """
import sys
sys.modules["phybench"] = None
from phybench_v2.labs import open_task_lab
from phybench_v2.registry import load_formal_50_ids
for task in load_formal_50_ids():
    with open_task_lab(task, seed=23, difficulty="L4") as lab:
        assert type(lab.underlying).__module__.startswith("phybench_v2.tasks")
        assert lab.dispatch("help")["success"], task
        assert lab.dispatch("lab_op_calculate", kwargs={
            "program": {"outputs": {"x": "sqrt(4)"}}
        })["success"], task
"""
        subprocess.run([sys.executable, "-B", "-c", source], check=True)


if __name__ == "__main__":
    unittest.main()
