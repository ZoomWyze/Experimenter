"""Verification for the six BenchTop shared laboratories covering all 50 formal tasks."""

from __future__ import annotations

import importlib.util
import unittest

from phybench_v2.labs import LAB_CLASSES, get_lab_for_task, list_all_lab_tasks, open_task_lab
from phybench_v2.registry import (
    BLOCKED_SC_TASKS,
    ENFORCE_SC_BLOCK,
    MATERIAL_LEDGER_TASKS,
    NATIVE_V2_PROTOTYPE_TASKS,
    SHARED_LAB_TASKS,
    load_formal_50_ids,
)

HAS_NUMPY = importlib.util.find_spec("numpy") is not None


class TestSharedLabs50(unittest.TestCase):
    def test_six_labs_partition_formal_50_exactly(self) -> None:
        self.assertEqual(len(LAB_CLASSES), 6)
        self.assertEqual(
            {k: len(v) for k, v in SHARED_LAB_TASKS.items()},
            {
                "lab1_electrical": 9,
                "lab2_optics": 7,
                "lab3_thermal": 3,
                "lab4_chemistry": 19,
                "lab5_fluid": 4,
                "lab6_mechanics": 8,
            },
        )
        all_tasks = list_all_lab_tasks()
        formal_50 = load_formal_50_ids()
        self.assertEqual(len(all_tasks), 50)
        self.assertEqual(len(set(all_tasks)), 50)
        self.assertEqual(set(all_tasks), set(formal_50))
        self.assertFalse(ENFORCE_SC_BLOCK)

    def test_explicit_sc_block_still_enforced_when_requested(self) -> None:
        for tid in BLOCKED_SC_TASKS:
            with self.assertRaises(PermissionError):
                open_task_lab(tid, seed=0, difficulty="L1", enforce_sc_block=True)

    @unittest.skipUnless(HAS_NUMPY, "canonical task plugins require numpy")
    def test_all_50_tasks_open_in_shared_labs(self) -> None:
        formal_50 = load_formal_50_ids()
        for tid in formal_50:
            lab_cls = get_lab_for_task(tid)
            with open_task_lab(tid, seed=0, difficulty="L1") as ep:
                setup = ep.public_setup()
                self.assertEqual(ep.lab_id, lab_cls.lab_id)
                self.assertEqual(setup["lab_id"], lab_cls.lab_id)
                self.assertEqual(setup["task_id"], tid)
                self.assertEqual(ep.native_v2, tid in NATIVE_V2_PROTOTYPE_TASKS)
                self.assertFalse(ep.sc_audit_pending)
                self.assertTrue(ep.g01_human_signed)
                self.assertEqual(ep.uses_material_ledger, tid in MATERIAL_LEDGER_TASKS)
                if ep.uses_material_ledger:
                    self.assertIsNotNone(ep.ledger)
                self.assertIsNotNone(ep.kernel)
                self.assertIsNotNone(ep.tracker)


if __name__ == "__main__":
    unittest.main()
