"""Regression tests for task-agnostic tool catalog de-aliasing and 49 atomic station specs."""

from __future__ import annotations

import pathlib
import unittest

from phybench_v2.labs import open_task_lab
from phybench_v2.labs.atomic_assets import (
    ATOMIC_STATION_ASSETS,
    build_atomic_lab_manifest,
    get_atomic_asset_spec,
    validate_atomic_coverage,
)
from phybench_v2.labs.shared_scene import SHARED_LAB_SCENES
from phybench_v2.labs.tool_naming import (
    FUNCTIONAL_TO_TASK_TOOL,
    TASK_TOOL_TO_FUNCTIONAL,
    dealias_tool_name,
    resolve_tool_name,
)
from phybench_v2.registry import SHARED_LAB_TASKS


class SharedLabDealiasingAndAtomicAssetsTests(unittest.TestCase):
    def test_bijective_functional_mapping(self) -> None:
        self.assertEqual(len(TASK_TOOL_TO_FUNCTIONAL), len(FUNCTIONAL_TO_TASK_TOOL))
        for raw, pub in TASK_TOOL_TO_FUNCTIONAL.items():
            self.assertTrue(pub == "submit" or pub.startswith("lab_op_"), f"unexpected public name: {pub}")
            self.assertEqual(dealias_tool_name(raw), pub)
            self.assertEqual(resolve_tool_name(pub, [raw]), raw)

    def test_all_50_catalogs_are_task_agnostic(self) -> None:
        for lab_id, tasks in SHARED_LAB_TASKS.items():
            for tid in tasks:
                with open_task_lab(tid, seed=0, difficulty="L1") as ep:
                    cat = ep.full_lab_tool_catalog()
                self.assertTrue(cat["task_agnostic"])
                self.assertNotIn("task_tools", cat)
                self.assertNotIn("legacy_task_tools", cat)
                for tool_name in cat["tools"]:
                    self.assertNotIn(tid, tool_name, f"{tid} leaked into {tool_name}")
                    self.assertTrue(
                        tool_name == "submit" or tool_name.startswith("lab_"),
                        f"{lab_id}/{tid} exposed non-functional tool name: {tool_name}",
                    )

    def test_dispatch_accepts_functional_aliases(self) -> None:
        ep = open_task_lab("circuit", seed=0, difficulty="L1")
        self.addCleanup(ep.close)
        out = ep.dispatch("lab_op_switch_close")
        self.assertTrue(out.get("success", True), out)
        bad = ep.dispatch("truth")
        self.assertFalse(bad["success"])

    def test_all_49_atomic_stations_mapped_to_real_v1_scenes(self) -> None:
        self.assertEqual(validate_atomic_coverage(), [])
        self.assertEqual(len(ATOMIC_STATION_ASSETS), 49)
        repo_tasks = pathlib.Path(__file__).resolve().parents[2] / "src" / "phybench" / "tasks"
        for lab_id, scene in SHARED_LAB_SCENES.items():
            manifest = build_atomic_lab_manifest(lab_id)
            self.assertEqual(manifest["station_count"], len(scene.stations))
            for st in scene.stations:
                spec = get_atomic_asset_spec(lab_id, st.instrument_id)
                self.assertTrue((repo_tasks / spec.source_task_id / "isaac_scene.py").is_file())
                self.assertGreater(len(spec.include_substrings), 0)


if __name__ == "__main__":
    unittest.main()
