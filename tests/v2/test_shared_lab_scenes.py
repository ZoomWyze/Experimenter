"""Geometry, non-overlap, and full-catalog checks for the 6 shared 3D lab bench scenes."""

from __future__ import annotations

import unittest

from phybench_v2.labs import (
    LAB_CLASSES,
    SHARED_LAB_SCENES,
    build_lab_scene_manifest,
    open_task_lab,
)


class TestSharedLabScenes(unittest.TestCase):
    def test_all_6_shared_lab_scenes_have_zero_overlaps_and_fit_bench(self) -> None:
        self.assertEqual(set(SHARED_LAB_SCENES.keys()), set(LAB_CLASSES.keys()))
        total_stations = 0
        for lab_id, scene in SHARED_LAB_SCENES.items():
            self.assertGreaterEqual(len(scene.stations), 5, f"{lab_id} needs >=5 bench stations")
            total_stations += len(scene.stations)
            issues = scene.validate_geometry()
            self.assertEqual(issues, [], f"{lab_id} geometry issues: {issues}")
            manifest = build_lab_scene_manifest(lab_id)
            self.assertEqual(manifest["station_count"], len(scene.stations))
            self.assertEqual(len(manifest["overview_camera"]["position_m"]), 3)
        self.assertEqual(total_stations, 49)

    def test_full_lab_tool_catalog_exposes_all_bench_stations_without_oracle(self) -> None:
        with open_task_lab("circuit", seed=1, difficulty="L1") as ep:
            cat = ep.full_lab_tool_catalog()
            self.assertEqual(cat["lab_id"], "lab1_electrical")
            self.assertEqual(len(cat["stations"]), 12)
            station_ids = {s["instrument_id"] for s in cat["stations"]}
            # Includes non-circuit electrical instruments so model must choose!
            self.assertIn("electromagnet", station_ids)
            self.assertIn("fra_eis", station_ids)
            self.assertIn("oscilloscope", station_ids)
            self.assertIn("probe_array", station_ids)
            self.assertNotIn("task_tools", cat)
            self.assertNotIn("physics_truth", cat["tools"])
            self.assertNotIn("physics_truth", cat["all_lab_tools"])

        with open_task_lab("refraction", seed=1, difficulty="L1") as ep:
            cat = ep.full_lab_tool_catalog()
            self.assertEqual(cat["lab_id"], "lab2_optics")
            self.assertEqual(len(cat["stations"]), 8)
            self.assertIn("michelson", {s["instrument_id"] for s in cat["stations"]})
            self.assertIn("xrd_scanner", {s["instrument_id"] for s in cat["stations"]})


if __name__ == "__main__":
    unittest.main()
