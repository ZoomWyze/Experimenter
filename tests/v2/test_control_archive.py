"""Synthetic archive verification, no numerical tasks or scoring."""
import unittest
from dataclasses import asdict

from phybench_v2.core.state import LabKernel
from tools.repository.capture_native_controls import PLANS, compare, verify_steps


def synthetic(level):
    task = "rc_circuit_fault"
    kernel = LabKernel(episode_id="synthetic", task_id=task)
    steps = []
    for i, (name, args) in enumerate(PLANS[task]):
        acq = name == "wait_and_measure"
        rid = f"{level}-sample-{i}"
        perturbed = level == "L2" and i in (1, 10)
        payload = {"reading_id": rid, "capacitor_v": float(perturbed)} if acq else {}
        kernel.run_action(name, lambda _: payload, is_acquisition=acq)
        steps.append({"action": [name, args], "before": {}, "after": {},
                      "event": asdict(kernel.events[-1]), "delivered": [rid] if acq else [],
                      "targets": [[rid, "capacitor_v"]] if perturbed else []})
    return {"task": task, "seed": 0, "level": level, "steps": steps}


class ArchiveTests(unittest.TestCase):
    def test_unmatched_exposure(self):
        clean, changed = synthetic("L1"), synthetic("L2")
        verify_steps(clean)
        verify_steps(changed)
        self.assertEqual(compare(clean, changed), [0, 8])
        changed["steps"][1]["targets"] = []
        with self.assertRaises(ValueError):
            compare(clean, changed)

    def test_broken_chain_or_missing_receipt(self):
        for key in ("event", "delivered"):
            record = synthetic("L1")
            if key == "event":
                record["steps"][1][key]["payload"]["capacitor_v"] = 42
            else:
                record["steps"][1][key] = []
            with self.assertRaises(ValueError):
                verify_steps(record)

    def test_physical_drift(self):
        clean, changed = synthetic("L1"), synthetic("L2")
        changed["steps"][0]["after"]["clock_s"] = 1
        with self.assertRaises(ValueError):
            compare(clean, changed)
