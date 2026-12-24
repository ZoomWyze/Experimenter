"""Cross-entry SC8 regressions. Use displayed data to prepare actual submissions."""
from __future__ import annotations

import math
from pathlib import Path
import subprocess
import sys
import unittest

from phybench_v2.labs import open_task_lab
from phybench_v2.labs.p0 import REBUILT, Session
from phybench_v2.registry import G01_HUMAN_SIGNED_TASKS, SC_AUDIT_PENDING_TASKS
from tools.repository.j_native_check import LEVELS, controls, episode
from tools.repository.j_kernel_server import run
from tools.repository.check_p0_paths import run as replay


class SC8Migration(unittest.TestCase):
    def test_native_paths_without_legacy_package(self):
        source = """
import sys
sys.modules["phybench"] = None
from phybench_v2.labs import open_task_lab
from tools.repository.check_p0_paths import SPECIAL, run
for task in SPECIAL:
    with open_task_lab(task, difficulty="L4") as lab:
        assert lab.dispatch("help")["success"]
        response = lab.dispatch("lab_op_calculate", kwargs={"program":{"outputs":{"x":"sqrt(4)"}}})
        assert response["result"]["outputs"]["x"] == 2
        assert lab.kernel.tool_step == 2
    row = {}
    run(task, 0, "L4", row)
    assert row["passed"]
"""
        subprocess.run([sys.executable, "-B", "-c", source], check=True)

    def test_column_peak_recovery(self):
        for seed, level in ((2, "L4"), (3, "L2"), (35, "L4")):
            row = {}
            replay("column_chromatography_prep", seed, level, row)
            self.assertTrue(row["passed"] and row["missed_review_rejected"])

    def test_single_route_and_paired_public_contract(self):
        self.assertEqual(set(), SC_AUDIT_PENDING_TASKS)
        self.assertTrue(set(REBUILT).issubset(G01_HUMAN_SIGNED_TASKS))
        self.assertEqual(len(G01_HUMAN_SIGNED_TASKS), 50)
        for task, engine in REBUILT.items():
            task_dir = Path(__file__).resolve().parents[2] / "src/phybench_v2/tasks"
            self.assertFalse((task_dir / (task + ".py")).exists())
            with self.assertRaises(PermissionError):
                open_task_lab(task, enforce_sc_block=True)
            contract = None
            for level in LEVELS:
                for options in ({}, {"profile": "prototype"}, {"prefer_native": False},
                                {"visual_only": True, "profile": "prototype"}):
                    with self.subTest(task=task, level=level, options=options), open_task_lab(
                        task, seed=7, difficulty=level, **options
                    ) as lab:
                        self.assertIsInstance(lab, Session)
                        self.assertIs(type(lab.underlying), engine)
                        self.assertFalse(lab.sc_audit_pending)
                        self.assertTrue(lab.g01_human_signed)
                        self.assertFalse(lab.dispatch("physics_truth")["success"])
                        help_data = lab.dispatch("help")["result"]
                        if contract is None:
                            contract = help_data
                        self.assertEqual(help_data, contract)

    def test_public_solution_repair_delivery_review_and_freeze(self):
        for task in REBUILT:
            for level in LEVELS:
                with self.subTest(task=task, level=level):
                    row = {}
                    replay(task, 7, level, row)
                    self.assertTrue(row["passed"])
                    if level in ("L2", "L4"):
                        self.assertTrue(row["missed_review_rejected"])

    def test_fixed_controls_and_review_counterexamples(self):
        plan = controls()
        for task in REBUILT:
            with self.subTest(task=task):
                history = run(dict(task=task, level="L3", seed=0), plan, profile="prototype")["history"]
                self.assertEqual(sum("display" in item for item in history), 3)
                for wrong in (True, False):
                    episode(task, plan[task], "L4", 0, wrong)

    def test_time_and_pressure_are_independent_controls(self):
        task = "michelson_refractivity_identification"
        for level in ("L1", "L3"):
            with open_task_lab(task, difficulty=level) as lab:
                def read(p, t):
                    return lab.dispatch("measure_fringes", kwargs=dict(pressure_kpa=p, hold_s=t))
                for bad in (True, -1, 61, math.nan, math.inf):
                    self.assertFalse(read(50, bad)["success"])
                self.assertEqual(lab.kernel.acquisition_index, 0)
                self.assertEqual(read(0, 0)["result"]["fringe_count"], 0)
                a, b, c = [read(80, t)["result"]["fringe_count"] for t in (0, 40, 0)]
                self.assertEqual(a, c)
                self.assertEqual(a < b, level == "L3")
                self.assertEqual(lab.kernel.clock_s, 40)
                obsolete = dict(linear_fringes=80., curvature_fringes=3.,
                                observation_review=dict(status="consistent", readings=[]))
                self.assertFalse(lab.dispatch("submit", args=[obsolete])["success"])
                self.assertFalse(lab.kernel.submitted)

    def test_interventions_and_migrated_controls(self):
        with open_task_lab("ammeter_calibration_fault", difficulty="L3") as lab:
            self.assertTrue(lab.dispatch("set_range", kwargs=dict(range_name="high"))["success"])
            r = lab.dispatch("measure", kwargs=dict(source_v=1.5))["result"]
            self.assertGreater(r["reference_v"], .1)
            self.assertFalse(lab.dispatch("measure", kwargs=dict(source_v=1., current_a=.1))["success"])
            self.assertEqual(lab.kernel.acquisition_index, 1)
        for level in ("L1", "L3"):
            with open_task_lab("ph_meter_fault", difficulty=level) as lab:
                def ph(x, a):
                    return lab.dispatch("measure_ph", kwargs=dict(solution=x, sodium_activity=a))
                self.assertEqual(ph("buffer_7", .1)["result"]["ph"], ph(7, .1)["result"]["ph"])
                self.assertEqual(ph(12, 0)["result"]["ph"] > ph(12, .1)["result"]["ph"], level=="L3")
                self.assertFalse(ph("sample", 0)["success"])
            with open_task_lab("venturi_meter_fault_diagnosis", difficulty=level) as lab:
                p = lab.dispatch("measure_pressure", kwargs=dict(flow_l_min=8, seconds=60))["result"]
                self.assertEqual(lab.kernel.clock_s, 60)
                self.assertEqual(lab.kernel.acquisition_index, 1)
                self.assertEqual(p["pressure_pa"] < p["reference_pa"], level=="L3")
